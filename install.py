"""Install RulePair Wiki using official client CLIs. No model or project access."""

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ID = "rulepair-wiki@rulepair"
VERSION = "0.1.0"
CLIENTS = ("codex", "claude")
ARCHIVE_SHA256 = "dc9841d6447f7a4a28666293233e677f19400dd4eb3491124699fc9c8ae38e18"
MARKET_SHA256 = "f1d921efc99deb07ba5a28244ae49635105630288f2d126af5a746d24e1463b9"
URLS = (
    f"https://github.com/zzz1m/rulepair-wiki/releases/download/v{VERSION}/rulepair-wiki-{VERSION}.zip",
    "https://api.github.com/repos/zzz1m/rulepair-wiki/releases/assets/948490982",
)


def verify_market(root):
    """Only reuse a local marketplace with exactly this release's plugin and catalogs."""
    plugin = root / "plugins/rulepair-wiki"
    files = [
        root / d / "marketplace.json" for d in (".agents/plugins", ".claude-plugin")
    ]
    files.extend(sorted(p for p in plugin.rglob("*") if p.is_file()))
    digest = hashlib.sha256()
    for p in files:
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root):
            raise RuntimeError("Unexpected marketplace layout. No files replaced.")
        digest.update(p.relative_to(root).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(p.read_bytes()).digest())
    if digest.hexdigest() != MARKET_SHA256:
        raise RuntimeError(
            "Different rulepair marketplace or version. Left it unchanged."
        )


def download():
    for url in URLS:
        req = urllib.request.Request(
            url, headers={"Accept": "application/octet-stream"}
        )
        try:
            with urllib.request.urlopen(req, timeout=18) as response:
                data = response.read(2_000_000)
        except OSError:
            continue
        if hashlib.sha256(data).hexdigest() != ARCHIVE_SHA256:
            raise RuntimeError("Release checksum mismatch. Installation stopped.")
        return data
    raise RuntimeError(
        "Cannot download the pinned GitHub release. Check network access."
    )


def release():
    target = Path.home() / ".local/share/rulepair-wiki" / VERSION
    if target.is_symlink():
        raise RuntimeError("Unexpected installation symlink. Left it unchanged.")
    if not target.exists():
        data = download()
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as stage:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                archive.extractall(stage)
            root = Path(stage) / f"rulepair-wiki-{VERSION}"
            verify_market(root)
            (root / "wiki").chmod(0o755)
            root.rename(target)
    verify_market(target.resolve())
    return target.resolve()


def invoke(host, *args, output=False):
    cmd = [host, "plugin", *args]
    if output:
        cmd.append("--json")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode:
        raise RuntimeError(
            f"Command failed. Check permissions and CLI version for {host} plugin {' '.join(args[:2])}."
        )
    if output:
        return json.loads(proc.stdout)


def marketplace(host):
    doc = invoke(host, "marketplace", "list", output=True)
    rows = doc["marketplaces"] if host == "codex" else doc
    for row in rows:
        if row.get("name") != "rulepair":
            continue
        if host == "codex":
            local = row.get("marketplaceSource", {}).get("sourceType") == "local"
            path = row.get("root")
        else:
            local = row.get("source") == "directory"
            path = row.get("path") or row.get("installLocation")
        if local and path and Path(path).is_absolute():
            return Path(path).resolve()
        raise RuntimeError(
            "A different rulepair marketplace is configured. Left it unchanged."
        )
    return None


def installed(host):
    if host == "codex":
        rows = invoke(host, "list", "--marketplace", "rulepair", output=True)[
            "installed"
        ]
        return next(
            (r for r in rows if r.get("pluginId") == ID and r.get("installed")), None
        )
    rows = invoke(host, "list", output=True)
    return next(
        (r for r in rows if r.get("id") == ID and r.get("scope") == "user"), None
    )


def verify_files(host, root, row):
    if host == "codex":
        profile = Path(
            os.environ.get("CODEX_HOME", Path.home() / ".codex")
        ).expanduser()
        cached = profile / "plugins/cache/rulepair/rulepair-wiki" / VERSION
    else:
        cached = Path(row["installPath"])
    source = root / "plugins/rulepair-wiki"
    for path in source.rglob("*"):
        if (
            not path.is_file()
            or path.name in (".DS_Store",)
            or "__pycache__" in path.parts
        ):
            continue
        copy = cached / path.relative_to(source)
        if not copy.is_file() or copy.read_bytes() != path.read_bytes():
            raise RuntimeError(
                "Installed files are missing or different. Review the plugin in the client."
            )


def install(host, from_release):
    if not shutil.which(host):
        raise RuntimeError(f"{host} CLI not found on PATH.")
    root = marketplace(host)
    if root:
        if from_release:
            verify_market(root)
        elif root != ROOT:
            raise RuntimeError(
                "A different rulepair checkout is registered. Left it unchanged."
            )
    else:
        root = release() if from_release else ROOT
        invoke(host, "marketplace", "add", str(root))
        if marketplace(host) != root:
            raise RuntimeError("Could not verify the local marketplace path.")
    row = installed(host)
    if row is None:
        invoke(host, "add" if host == "codex" else "install", ID)
        row = installed(host)
        result = "installed"
    else:
        result = "already installed"
    if not row or row.get("version") != VERSION:
        raise RuntimeError(
            f"Could not verify {ID} v{VERSION}. Check the client's plugin list."
        )
    if row.get("enabled") is not True:
        raise RuntimeError(
            "Plugin is disabled. Kept your setting. Review it in the client."
        )
    verify_files(host, root, row)
    print(f"{host}: {result}, verified enabled v{VERSION} · {root}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "client", choices=["auto", *CLIENTS, "both"], default="auto", nargs="?"
    )
    parser.add_argument(
        "--release",
        action="store_true",
        help="Use a verified, persistent copy of the published plugin.",
    )
    args = parser.parse_args(argv)
    if sys.version_info < (3, 9):
        parser.error("RulePair Wiki setup needs Python 3.9 or later on PATH.")
    hosts = CLIENTS if args.client in ("auto", "both") else (args.client,)
    if args.client == "auto":
        hosts = [h for h in hosts if shutil.which(h)]
        if not hosts:
            parser.error(
                "Neither codex nor claude is on PATH. Install a supported CLI first."
            )
    failed = False
    succeeded = []
    for host in hosts:
        try:
            install(host, args.release)
            succeeded.append(host)
        except (
            OSError,
            RuntimeError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            subprocess.TimeoutExpired,
            zipfile.BadZipFile,
        ) as exc:
            failed = True
            print(f"{host}: {exc}", file=sys.stderr)
    print(
        "Project settings unchanged. No history imported or model calls made by the installer."
    )
    if "codex" in succeeded:
        print(
            "Open a new Codex session and review the two RulePair Wiki commands in /hooks."
        )
    if "claude" in succeeded:
        print("Restart Claude Code or reload plugins.")
    return int(failed)


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
