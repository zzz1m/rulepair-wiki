#!/usr/bin/env python3
"""RulePair Wiki · Compile project knowledge with your existing Codex or Claude Code CLI."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import collections
import datetime
import json
import subprocess
import webbrowser

from editor import LIMIT, fingerprint, organize, process, ranked, review_existing
from history import ingest
from storage import active, directory, load, lock, metric, now, private, read, save

VERSION = "0.1.0"


def capture(root, opts):
    locations = {
        "codex": Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        .expanduser()
        .resolve(),
        "claude": Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
        .expanduser()
        .resolve(),
    }
    if opts.source != "both":
        locations = {opts.source: locations[opts.source]}
    result = ingest(root, locations)
    rows = sorted(result["rows"], key=lambda r: (r["end"], r["id"]))
    if opts.through:
        cutoff = datetime.datetime.fromisoformat(opts.through.replace("Z", "+00:00"))
        if cutoff.tzinfo is None:
            raise ValueError("Use ISO timestamps with timezone")
        rows = [r for r in rows if r["end"] <= cutoff.timestamp() * 1000]
    counts = collections.Counter(r["host"] for r in rows)
    print(
        "Eligible turns · Codex",
        counts["codex"],
        "· Claude Code",
        counts["claude"],
        flush=True,
    )
    for name, counts in result["stats"].items():
        if counts.get("unsupportedIndex"):
            print(name, "· unsupported local history index")
        if counts.get("compressedSkipped"):
            print(name, "· compressed files skipped, Python 3.14+ recommended")
    return rows


def publish(p, root, state):
    if not state["notes"]:
        return
    from render import render

    render(p, root.name, state)


def update(p, root, rows, agent):
    state = load(p)
    new = []
    ids = set(state["seen"])
    for r in rows:
        key = fingerprint(r)
        if key not in ids:
            ids.add(key)
            new.append(r)
    if new:
        print(
            len(new),
            "new filtered turns →",
            agent,
            "·",
            (len(new) + LIMIT - 1) // LIMIT,
            "extraction batches, with one extra check per batch containing possible revisions",
            flush=True,
        )
    else:
        print("No new turns. No model calls.", flush=True)
    for off in range(0, len(new), LIMIT):
        batch = new[off : off + LIMIT]
        result = process(state, batch, agent)
        save(p / "state.json", state)
        metric(p, "learn", agent=agent, **result)
        print(
            f"{off + len(batch)}/{len(new)} · {result['added']} saved · {result['revised']} revisions · {result['skipped']} filtered",
            flush=True,
        )
        publish(p, root, state)
    if not new:
        publish(p, root, state)
    if not state["notes"]:
        print("No reusable evidence found yet.")
    return state


def queue(p, root, manual):
    with lock(p, wait=not manual):
        queued = private(p / "queue")
        for f in sorted(queued.glob("*.json")):
            if not manual and not active(p).get("auto"):
                break
            row = read(f)
            update(p, root, [row], row["host"])
            f.unlink(missing_ok=True)
        (p / "failed.json").unlink(missing_ok=True)


def arrange(p, root, state, agent):
    count = review_existing(state, agent)
    if count:
        print("Checked existing revision candidates:", count, flush=True)
    print("Grouping Wiki headings with", agent, flush=True)
    count = organize(state, agent)
    save(p / "state.json", state)
    metric(p, "organized", agent=agent, headings=count)
    publish(p, root, state)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Install from the checkout with ./wiki install both (or codex, claude).",
    )
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="action", required=True)
    for op, description in [
        ("check", "Count eligible turns locally, without model calls."),
        ("build", "Import selected history using an existing signed-in CLI."),
        (
            "organize",
            "Check outstanding edits and regroup headings into sections and articles.",
        ),
        ("enable", "Enable prompt recall and capture for this project only."),
        ("disable", "Stop recall and future collection for this project."),
        ("status", "Show active notes, live mode, and pending updates."),
        ("sync", "Process any queued turns using the originating client."),
        ("open", "Open the last compiled Wiki locally."),
        ("path", "Print the Wiki location."),
        ("search", "Search active source notes without making a model call."),
        ("render", "Rebuild the reader from saved notes without model calls."),
    ]:
        arg = sub.add_parser(op, help=description)
        if op == "search":
            arg.add_argument("query")
        arg.add_argument("project", nargs="?", default=".", type=Path)
        if op in ("check", "build"):
            arg.add_argument(
                "--source", choices=("both", "codex", "claude"), default="both"
            )
            arg.add_argument(
                "--through",
                metavar="UTC",
                help="Only use pairs completed by this ISO time.",
            )
        if op in ("build", "organize"):
            arg.add_argument(
                "--agent",
                choices=("codex", "claude"),
                required=True,
                help="Send filtered excerpts to this signed-in client.",
            )
        if op == "build":
            arg.add_argument(
                "--organize",
                action="store_true",
                help="Group the resulting headings with one additional CLI call.",
            )
            group = arg.add_mutually_exclusive_group()
            group.add_argument(
                "--last",
                type=int,
                default=16,
                help="Most recent eligible pairs. Default 16.",
            )
            group.add_argument(
                "--all",
                action="store_true",
                help="Process all eligible pairs. May use substantial quota.",
            )
            arg.add_argument("--open", action="store_true")
        if op == "enable":
            arg.add_argument(
                "--auto",
                action="store_true",
                help="Also call the originating CLI automatically after new turns.",
            )
    args = parser.parse_args()
    op = args.action
    root = args.project.expanduser().resolve(strict=True)
    p = directory(root, create=op in ("enable", "build"))
    if op in ("build", "check"):
        rows = capture(root, args)
        if op == "check":
            return
        if args.last < 1:
            parser.error("--last must be positive")
        if not rows:
            raise RuntimeError(
                "No eligible history for this exact folder. Use enable for future turns."
            )
        with lock(p):
            state = update(
                p, root, rows if args.all else rows[-args.last :], args.agent
            )
            if args.organize and state["notes"]:
                arrange(p, root, state, args.agent)
        if not (p / "Wiki/index.html").is_file():
            return
        op = "open" if args.open else "path"
    if not p:
        if op in ("status", "disable"):
            print("Off · no Wiki yet")
            return
        raise RuntimeError("No Wiki for this exact project. Start with check or build.")
    if op == "organize":
        with lock(p):
            arrange(p, root, load(p), args.agent)
        op = "path"
    if op == "enable":
        save(p / "enabled.json", dict(enabled=True, auto=args.auto, since=now()))
        print(
            "Recall and capture enabled for this exact project. "
            + (
                "New filtered turns will be sent to the originating CLI automatically."
                if args.auto
                else "Run sync to process queued turns."
            )
        )
    if op == "disable":
        (p / "enabled.json").unlink(missing_ok=True)
        for file in (p / "pending").glob("*.json"):
            file.unlink(missing_ok=True)
        print("Off. Saved notes and queued turns remain local.")
    if op == "sync":
        queue(p, root, True)
    if op == "render":
        with lock(p):
            publish(p, root, load(p))
        op = "path"
    if op == "status":
        state = load(p)
        notes = state["notes"]
        mode = active(p)
        print(
            json.dumps(
                dict(
                    live=bool(mode),
                    automatic=bool(mode.get("auto")),
                    turns=len(state["seen"]),
                    active=sum(not n["withdrawn"] for n in notes),
                    revisions=sum(bool(n["prior"]) for n in notes),
                    sources=collections.Counter(
                        x["host"] for x in state["seen"].values()
                    ),
                    editors=collections.Counter(
                        x["editor"] for x in state["seen"].values()
                    ),
                    queue=len(list((p / "queue").glob("*.json"))),
                    lastError=read(p / "failed.json"),
                    wiki=str(p / "Wiki/index.html")
                    if (p / "Wiki/index.html").exists()
                    else None,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
    if op == "search":
        for n in ranked(load(p)["notes"], args.query, 5):
            print(
                json.dumps(
                    {
                        k: n[k]
                        for k in (
                            "id",
                            "label",
                            "kind",
                            "summary",
                            "quote",
                            "time",
                            "from",
                        )
                    },
                    ensure_ascii=False,
                )
            )
    if op in ("path", "open"):
        page = p / "Wiki/index.html"
        if not page.is_file():
            raise RuntimeError("No Wiki pages yet. Run build or sync.")
        print(page)
        if op == "open":
            if sys.platform == "darwin":
                subprocess.run(["/usr/bin/open", page], check=True)
            else:
                webbrowser.open(page.as_uri())


if __name__ == "__main__":
    try:
        main()
    except BlockingIOError:
        sys.exit("An update is in progress. Run status to check it.")
    except (RuntimeError, ValueError, OSError) as exc:
        sys.exit(str(exc))
