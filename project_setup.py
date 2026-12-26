"""Install verified client plugins and initialize the exact project selected by the user."""

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install
from starter import rulepair_checkout, write_starter

ERRORS = (OSError, RuntimeError, ValueError, subprocess.SubprocessError, sqlite3.Error)


def project_path(value):
    root = Path(value).expanduser().resolve(strict=True)
    store = (
        Path(os.environ.get("RULEPAIR_HOME", Path.home() / ".rulepair-wiki"))
        .expanduser()
        .resolve()
    )
    if not root.is_dir() or root in (Path.home().resolve(), Path("/")):
        raise ValueError(
            "Start setup inside a project, not the home or filesystem root."
        )
    if root.is_relative_to(store) or store.is_relative_to(root):
        raise ValueError("Select a project outside the private Wiki store.")
    for folder in (root, *root.parents):
        if folder == HERE or rulepair_checkout(folder):
            raise ValueError(
                "Use the original project folder, not the RulePair checkout."
            )
    if not (root / ".git").exists():
        projects = 0
        for child in root.iterdir():
            if (
                not child.is_symlink()
                and (child / ".git").exists()
                and not rulepair_checkout(child)
            ):
                projects += 1
                if projects >= 2:
                    raise ValueError(
                        "This folder contains several repositories. Select one project."
                    )
    return root


def select_agent(preferred, hosts):
    if preferred:
        selected = preferred
    elif os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_ENTRYPOINT"):
        selected = "claude"
    elif os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID"):
        selected = "codex"
    elif len(hosts) == 1:
        selected = hosts[0]
    else:
        raise ValueError(
            "Specify the client running setup with --agent codex or --agent claude."
        )
    if selected not in hosts:
        raise RuntimeError(f"The selected {selected} CLI is unavailable.")
    return selected


def connect(hosts, agent):
    roots = {}
    failed = []
    for host in hosts:
        try:
            install.install(host, True)
            root = install.marketplace(host)
            if not root:
                raise RuntimeError("Missing marketplace after installation.")
            install.verify_market(root)
            roots[host] = root
        except (*ERRORS, KeyError, TypeError, AttributeError) as exc:
            print(f"{host}: {exc}", file=sys.stderr)
            failed.append(host)
    if agent not in roots:
        raise RuntimeError(
            "The current client was not verified. Project settings unchanged."
        )
    return roots, failed


def initialize(root, agent):
    """Use plugin storage and locking so a hook cannot race the initial import."""
    import storage
    import wiki

    p = storage.directory(root)
    page = p / "Wiki/index.html"
    with storage.lock(p):
        state = storage.load(p)
        marker = p / "setup.json"
        ready = storage.read(marker, {})
        previous = storage.active(p)
        error = None
        if page.is_symlink():
            raise RuntimeError("Unexpected Wiki page symlink. No changes made.")
        if not page.is_file() and state["notes"]:
            wiki.publish(p, root, state)
        if not state["notes"] and not ready.get("complete"):
            options = argparse.Namespace(source=agent, through=None)
            try:
                rows = wiki.capture(root, options)
                if rows:
                    state = wiki.update(p, root, rows[-8:], agent)
            except ERRORS as exc:
                error = type(exc).__name__
                print(
                    f"History import incomplete ({error}). Check client login and quota. Retry setup.",
                    file=sys.stderr,
                )
                state = storage.load(p)
        if not state["notes"] and not page.is_file():
            write_starter(p, root)
        if not page.is_file() or page.stat().st_size == 0:
            raise RuntimeError("No readable Wiki. Automatic learning was not changed.")
        if not (previous.get("enabled") and previous.get("auto")):
            storage.save(
                p / "enabled.json", dict(enabled=True, auto=True, since=storage.now())
            )
        live = storage.active(p)
        if not (live.get("enabled") and live.get("auto")):
            raise RuntimeError("Unable to verify automatic learning.")
        if not ready.get("complete") and not error:
            storage.save(marker, dict(complete=True, at=storage.now()))
        return dict(
            project=str(root),
            wiki=str(page),
            agent=agent,
            page="knowledge" if state["notes"] else "project overview",
            turns=len(state["seen"]),
            active=sum(not n["withdrawn"] for n in state["notes"]),
            automatic=True,
            importError=error,
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument(
        "--agent", choices=install.CLIENTS, help="The client running setup."
    )
    parser.add_argument(
        "--only", choices=install.CLIENTS, help="Install for this client only."
    )
    args = parser.parse_args(argv)
    root = project_path(args.project)
    hosts = [
        h
        for h in install.CLIENTS
        if (not args.only or h == args.only) and shutil.which(h)
    ]
    if not hosts:
        raise RuntimeError("No supported client CLI found.")
    agent = select_agent(args.agent or args.only, hosts)
    print(
        f"Project: {root}\nInitial Wiki: up to 8 filtered {agent} turns via {agent}. Automatic learning uses client quota.",
        flush=True,
    )
    roots, failed = connect(hosts, agent)
    sys.path.insert(0, str(roots[agent] / "plugins/rulepair-wiki"))
    report = initialize(root, agent)
    report.update(verified=list(roots), failed=failed, version=install.VERSION)
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if "codex" in roots:
        print("Open a new Codex session. Review RulePair Wiki in /hooks if prompted.")
    if "claude" in roots:
        print("Restart Claude Code or reload plugins.")
    return int(bool(failed) or bool(report["importError"]))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        sys.exit(main())
    except BlockingIOError:
        sys.exit("A Wiki update is running. Retry setup after it finishes.")
    except ERRORS as exc:
        sys.exit(str(exc))
