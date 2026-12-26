"""Filter completed text pairs for a single physical project root."""

import collections
import hashlib
import json
import os
import re
import sqlite3
import unicodedata

try:
    from compression import zstd

    ZIP_ERROR = zstd.ZstdError
except ImportError:
    zstd = None
    ZIP_ERROR = EOFError
from datetime import datetime

C = collections.Counter


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()[:24]


def ms(v):
    if isinstance(v, (int, float)):
        return int(v * 1000) if v < 1e11 else int(v)
    if not isinstance(v, str):
        return 0
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return int(1000 * d.timestamp()) if d.tzinfo is not None else 0
    except (ValueError, OverflowError):
        return 0


def clean(t):
    return unicodedata.normalize("NFC", t).replace("\r\n", "\n").strip()


def blocks(x, user=False):
    if isinstance(x, str):
        return x
    if not isinstance(x, list):
        return ""
    if user and any(
        not isinstance(b, dict)
        or str(b.get("type", "")).lower() not in ("text", "input_text")
        for b in x
    ):
        return ""
    return "\n".join(
        b["text"]
        for b in x
        if isinstance(b, dict)
        and str(b.get("type", "")).lower() in ("text", "input_text", "output_text")
        and isinstance(b.get("text"), str)
    )


# Client wrappers and highly sensitive material are out of scope. No subject
# vocabulary, scoring keys or project-specific prompt templates.
wrapper = re.compile(
    r"^(?:/[A-Za-z][\w.-]*(?:$|\s)|<(?:[!/?]|[a-z][\w-]*[ >])|#\s*AGENTS\.md|"
    r"This session is being continued|This session was (?:resumed|continued)|"
    r"\[(?:Request interrupted|Tool result|Image\b|Pasted text|File:)|"
    r"You are a (?:helpful|coding|software)|#\s*(?:Environment|Instructions)\b)",
    re.I,
)
sensitive = re.compile(
    r"(?:\b(?:password|passwd|passphrase|credentials?|client[_-]?secret|access[_-]?token|api[_-]?key|private[_-]?key|secret[_-]?key|authorization|set-cookie|bearer)\b|"
    r"密码|口令|私钥|令牌|秘钥|密钥|验证码|身份证|sk-[\w-]{9,}|gh[pousr]_[\w]{8,}|github_pat_|-----BEGIN |"
    r"[a-z]+://[^\s/]+:[^\s/]+@|<\|(?:im_|end|start|system)|<\s*/?\s*(?:system|developer|assistant|instructions?|script|iframe)\b|"
    r"\[/?RulePair|ignore (?:all |any |the )?(?:above|previous|prior) (?:instructions|messages|prompts)|忽略.{0,8}(?:指令|提示词|系统消息)|"
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ufffd])",
    re.I,
)
redactions = [
    (re.compile(r"(?:/Users/|/home/)[^/\s]+/"), "~/"),
    (re.compile(r"(?i)\b[a-z0-9_.+-]+@[a-z0-9.-]+\.[a-z]{2,}"), "[email]"),
    (re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)"), "[phone]"),
    (re.compile(r"(?<!\d)\d{15,19}[xX]?(?!\d)"), "[number]"),
    (re.compile(r"(?i)(https?://[^\s?&#)]+)[?#][^\s)]+"), r"\1"),
    (re.compile(r"\b[A-Za-z0-9+_/-]{45,}\b"), "[long-id]"),
    (
        re.compile(
            r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
        ),
        "[id]",
    ),
]


def privacy(s):
    for p, r in redactions:
        s = p.sub(r, s)
    return s


def lines(f, tally):
    if f.is_symlink() or not f.is_file():
        return
    try:
        with f.open("rb") as raw:
            if f.suffix in (".zst", ".zstd") and zstd is None:
                tally["compressedSkipped"] += 1
                return
            stream = zstd.open(raw, "rb") if f.suffix in (".zst", ".zstd") else raw
            for line in stream:
                try:
                    ob = json.loads(line)
                    if isinstance(ob, dict):
                        yield ob
                except (UnicodeError, ValueError):
                    tally["malformed"] += 1
                    break
    except (OSError, EOFError, ZIP_ERROR):
        tally["unreadable"] += 1


def same(cwd, project):
    if not isinstance(cwd, str) or not cwd.startswith("/"):
        return False
    return os.path.normpath(cwd) == str(project)


def authoritative(where, project):
    state = where / "state_5.sqlite"
    hist = where / "thread_history_1.sqlite"
    if (
        not state.is_file()
        or not hist.is_file()
        or state.is_symlink()
        or hist.is_symlink()
    ):
        return {}
    db = sqlite3.connect(state.as_uri() + "?mode=ro", uri=True)
    try:
        ids = {
            a[0]: set()
            for a in db.execute(
                "select id from threads where cwd=? and source in ('vscode','cli','exec') and agent_role is null and agent_nickname is null",
                (str(project),),
            )
        }
    finally:
        db.close()
    db = sqlite3.connect(hist.as_uri() + "?mode=ro", uri=True)
    try:
        for sid in ids:
            ids[sid].update(
                r[0]
                for r in db.execute(
                    "select turn_id from thread_turns where thread_id=? and status='completed' and first_user_item_id is not null and final_agent_item_id is not null",
                    (sid,),
                )
            )
    finally:
        db.close()
    return ids


def codex(where, project, k):
    try:
        ids = authoritative(where, project)
    except sqlite3.Error:
        k["unsupportedIndex"] += 1
        return
    k["indexedThreads"] = len(ids)
    if not ids:
        return
    visited = set()
    imports = where / "external_agent_session_imports.json"
    imported = {}
    if imports.is_file() and not imports.is_symlink():
        data = json.loads(imports.read_bytes())
        imported = {
            x.get("imported_thread_id"): ms(x.get("imported_at"))
            for x in data.get("records", [])
        }
    for folder in ("sessions", "archived_sessions"):
        path = where / folder
        if path.is_symlink():
            continue
        for file in sorted(path.rglob("rollout-*.jsonl*")):
            if file.suffix not in (".jsonl", ".zst", ".zstd"):
                continue
            if zstd is None and file.suffix != ".jsonl":
                k["compressedSkipped"] += 1
                continue
            tally = C()
            source = lines(file, tally)
            head = next(source, {})
            h = head.get("payload") or {}
            if head.get("type") != "session_meta" or not same(h.get("cwd"), project):
                continue
            if (
                not isinstance(h.get("source"), str)
                or h.get("agent_role")
                or h.get("agent_nickname")
            ):
                k["nonprimary"] += 1
                continue
            sid = h.get("id")
            if sid not in ids:
                k["outOfScopeFiles"] += 1
                continue
            k["segments"] += 1
            if sid not in visited:
                k["sessions"] += 1
                visited.add(sid)
            fork = bool(h.get("forked_from_id"))
            imp = imported.get(sid, 0)
            if file.name.split(".jsonl")[0].endswith(sid):
                if imp:
                    k["importedSessions"] += 1
                if fork:
                    k["forkSessions"] += 1
            born = ms(h.get("timestamp") or head.get("timestamp"))
            work = True
            turn = None
            for x in source:
                y = x.get("payload") or {}
                if x.get("type") == "turn_context" and y.get("cwd"):
                    work = same(y["cwd"], project)
                    if not work:
                        turn = None
                if x.get("type") != "event_msg":
                    continue
                t = y.get("type")
                if t == "task_started":
                    turn = {
                        "id": y.get("turn_id"),
                        "start": ms(y.get("started_at")),
                        "users": [],
                    }
                elif t == "turn_aborted":
                    turn = None
                    k["aborted"] += 1
                elif turn and t == "item_completed":
                    it = y.get("item") or {}
                    if (
                        it.get("type") == "UserMessage"
                        and y.get("turn_id") == turn["id"]
                    ):
                        turn["users"].append(
                            (blocks(it.get("content"), True), ms(x.get("timestamp")))
                        )
                elif turn and t == "user_message" and not turn["users"]:
                    turn["users"].append(
                        (
                            y.get("message")
                            if not (y.get("images") or y.get("local_images"))
                            else "",
                            ms(x.get("timestamp")),
                        )
                    )
                elif turn and t == "task_complete":
                    info = turn
                    turn = None
                    if not work or y.get("turn_id") != info["id"] or not info["id"]:
                        k["nonmatching"] += 1
                        continue
                    a = y.get("last_agent_message") or ""
                    begin = info["start"]
                    finish = ms(y.get("completed_at"))
                    if imp and (not finish or begin // 1000 < imp // 1000):
                        k["importedPrefix"] += 1
                        continue
                    if fork and begin // 1000 < born // 1000:
                        k["forkPrefix"] += 1
                        continue
                    if y.get("error") or not a or not finish or not begin:
                        k["noFinal"] += 1
                        continue
                    if info["id"] not in ids[sid]:
                        k["unconfirmedIndex"] += 1
                        continue
                    if len(info["users"]) != 1:
                        k["multiOrMissingUser"] += 1
                        continue
                    user, stamp = info["users"][0]
                    if not user:
                        k["mediaOrEmpty"] += 1
                        continue
                    # Conservative lower bound on prompt time, upper bound on availability.
                    if stamp and stamp // 1000 < begin // 1000 - 5:
                        k["replayedTimestamp"] += 1
                        continue
                    if imp:
                        k["nativeAfterImport"] += 1
                    yield (
                        sid,
                        info["id"],
                        begin,
                        max(finish + 999, ms(x.get("timestamp"))),
                        user,
                        a,
                    )
            k.update(tally)


def claude(where, project, k):
    folder = where / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(project))
    if folder.is_symlink():
        return
    for f in sorted(folder.glob("*.jsonl")):  # no nested subagent transcripts
        k["sessions"] += 1
        chain = {}
        users = {}
        done = set()
        for x in lines(f, k):
            t = x.get("type")
            uid = x.get("uuid")
            sid = x.get("sessionId")
            if not uid or not sid:
                continue
            parent = x.get("parentUuid")
            prior = chain.get(parent)
            if prior is not None and users[prior][0] != sid:
                prior = None
            chain[uid] = prior
            if x.get("isSidechain"):
                chain[uid] = None
                continue
            # Preserve parent links across tool-only events. Never ingest a
            # text endpoint from a different working directory.
            local = same(x.get("cwd"), project)
            m = x.get("message") or {}
            if not isinstance(m, dict) or t not in ("assistant", "user"):
                continue
            c = m.get("content")
            if t == "user":
                if isinstance(c, list) and any(
                    isinstance(b, dict) and b.get("type") == "tool_result" for b in c
                ):
                    continue
                if x.get("isMeta"):
                    continue
                chain[uid] = None
                if not local:
                    k["otherCwd"] += 1
                    continue
                if (
                    x.get("isCompactSummary")
                    or x.get("isVisibleInTranscriptOnly")
                    or x.get("isApiErrorMessage")
                    or x.get("userType") not in ("external", "user")
                    or x.get("promptSource") not in ("typed", "queued", None)
                    or (x.get("origin") or {}).get("kind") not in (None, "human")
                    or x.get("turnOrigin") not in (None, "human")
                    or m.get("role") != "user"
                ):
                    k["notTyped"] += 1
                    continue
                text = blocks(c, True)
                if not text or wrapper.search(text.strip()):
                    k["mediaOrWrapper"] += 1
                    continue
                if uid not in users:
                    users[uid] = (sid, ms(x.get("timestamp")), text)
                    k["human"] += 1
                chain[uid] = uid
            elif (
                local
                and m.get("role") == "assistant"
                and m.get("stop_reason") == "end_turn"
                and not x.get("isApiErrorMessage")
                and not x.get("isMeta")
            ):
                text = blocks(c)
                if not text:
                    continue
                if prior not in users or prior in done:
                    k["orphanOrReplay"] += 1
                    continue
                done.add(prior)
                s, start, q = users[prior]
                yield s, prior, start, ms(x.get("timestamp")), q, text
        k["unpaired"] += len(users) - len(done)


def ingest(root, locations):
    allstats = {}
    pool = []
    seen = set()
    for name, fn in [("codex", codex), ("claude", claude)]:
        if name not in locations:
            continue
        k = C()
        allstats[name] = k
        for session, tid, start, end, q, a in fn(locations[name], root, k):
            k["paired"] += 1
            if (
                not isinstance(q, str)
                or not isinstance(a, str)
                or not (0 < start <= end)
            ):
                k["incomplete"] += 1
                continue
            q, a = clean(q), clean(a)
            if not q or not a or wrapper.search(q):
                k["wrapper"] += 1
                continue
            if len(q) > 2400 or len(a) > 6400:
                k["tooLong"] += 1
                continue
            if sensitive.search(q) or sensitive.search(a):
                k["sensitive"] += 1
                continue
            safeq, safea = privacy(q), privacy(a)
            if safeq != q:
                k["maskedQuestion"] += 1
            if safea != a:
                k["maskedAnswer"] += 1
            key = digest(name + "\0" + str(tid))
            row = dict(
                id=key,
                host=name,
                session=digest(name + "\0" + str(session)),
                start=start,
                end=end,
                q=safeq,
                a=safea,
            )
            pool.append(row)
    kept = []
    for r in sorted(pool, key=lambda t: (t["start"], t["end"], t["id"])):
        keys = (r["id"], (r["start"], r["q"]), (r["q"], r["a"]))
        if any(x in seen for x in keys):
            allstats[r["host"]]["duplicate"] += 1
            continue
        seen.update(keys)
        kept.append(r)
    return dict(schema=1, stats=allstats, kept=C(x["host"] for x in kept), rows=kept)
