"""Register the checkout with the requested clients via their official CLIs."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ID = "rulepair-wiki@rulepair"


def invoke(*cmd):
    return subprocess.run(cmd, text=True, capture_output=True, timeout=100)


def install(host):
    if not shutil.which(host):
        raise RuntimeError(
            f"{host} CLI is missing. Install that client or select just the other client."
        )
    listed = invoke(host, "plugin", "marketplace", "list", "--json")
    if listed.returncode:
        raise RuntimeError(
            f"Unable to list {host} marketplaces. Check the CLI version."
        )
    doc = json.loads(listed.stdout)
    sources = doc["marketplaces"] if isinstance(doc, dict) else doc
    item = next((row for row in sources if row.get("name") == "rulepair"), None)
    if item:
        paths = [
            item.get(k)
            for k in ("path", "root", "installLocation", "directory", "source")
        ]
        if not any(
            isinstance(x, str)
            and Path(x).is_absolute()
            and (Path(x).resolve() == ROOT or ROOT in Path(x).resolve().parents)
            for x in paths
        ):
            raise RuntimeError(
                f"{host} already has a different marketplace named rulepair. Review it before installing."
            )
    else:
        add = invoke(host, "plugin", "marketplace", "add", str(ROOT))
        if add.returncode:
            raise RuntimeError(
                f"{host} failed to add the local marketplace. Check permissions."
            )
    action = "add" if host == "codex" else "install"
    result = invoke(host, "plugin", action, ID)
    if result.returncode:
        raise RuntimeError(f"Check {host} plugin {action} {ID}")
    print(
        host,
        ID,
        "installed. Start a new session. Review the two project hooks when prompted.",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "client", choices=["codex", "claude", "both"], default="both", nargs="?"
    )
    selected = parser.parse_args().client
    try:
        for host in ["codex", "claude"] if selected == "both" else [selected]:
            install(host)
    except (RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
        parser.exit(1, str(e) + "\n")
