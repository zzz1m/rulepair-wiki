# RulePair Wiki project setup

The standard install for a project installs the available plugins, creates the first private Wiki and configures automatic learning. Apply this workflow only to an installation request. For a request limited to plugins, see the last section.

## For the agent doing the installation

1. Keep the user's **original working directory** as the project. Use the exact folder where they use the client. If they specify a different project, use that path. Avoid home, a parent containing multiple repositories, the RulePair source tree and temporary download folders.
2. Tell the user what setup includes. The initial import can send up to eight filtered exchanges from the current client for this directory to its model provider. Automatic learning can use plan quota after future exchanges. Honor client permissions and any narrower scope the user gives.
3. Use an existing checkout of this repository or get the main branch in a temporary directory outside the project. Move only your own newly created, unmodified temporary checkout out of the project if needed. Leave any pre-existing folders intact. The entry point is `sh /path/to/rulepair-wiki/setup.sh "$project" --agent codex` in Codex or `sh /path/to/rulepair-wiki/setup.sh "$project" --agent claude` in Claude Code. Use `--only codex` or `--only claude` if the user requests one client. Setup selects the runtime, registers a verified persistent copy and prints a JSON report. No need to keep the temporary checkout. No package manager or model download is involved.
4. Check the exit code, report and local page. Return a clickable link to `wiki`, project, verified clients, number of imported turns and automatic learning status. A nonzero exit can mean partial success. A local overview with zero conversational notes is a valid start. Do not invent history or describe a failed import as successful.
5. Remind the user to open a new session. In Codex they may need to review the two RulePair Wiki commands in `/hooks`. Restart Claude Code or reload plugins. Never modify hook trust or client permissions. Enabled settings do not prove that the next hook has run.

## If a checkout is unavailable

From the user's project, the following alternative downloads only a pinned source archive, verifies it and uses the same setup entry point. Set `client` to the client doing the work. Use the existing Python 3 runtime on macOS. The launcher selects an available compatible interpreter.

```sh
client=codex
python3 -IB - "$client" <<'PY'
import hashlib, io, pathlib, subprocess, sys, tempfile, urllib.request, zipfile
rev = "9a127606f86bfe769aac8c3c9dcc71bd9c1f1e31"
url = f"https://codeload.github.com/zzz1m/rulepair-wiki/zip/{rev}"
with urllib.request.urlopen(url, timeout=30) as source:
    data = source.read(2_000_000)
expected = "056e5b43e60c125d1c08e2e3945a6e678935b072686576169d1f852ecad4c8f1"
if hashlib.sha256(data).hexdigest() != expected:
    raise SystemExit("Setup archive changed. Check the repository before proceeding.")
with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(io.BytesIO(data)) as archive:
    for name in ("setup.sh", "install.py", "project_setup.py", "starter.py"):
        (pathlib.Path(tmp) / name).write_bytes(archive.read(f"rulepair-wiki-{rev}/{name}"))
    subprocess.run(["sh", str(pathlib.Path(tmp) / "setup.sh"), str(pathlib.Path.cwd()),
                    "--agent", sys.argv[1]], check=True)
PY
```

The plugin itself is pinned to v0.1.0. Its archive is separately checked by `install.py`. New installations use `~/.local/share/rulepair-wiki/0.1.0/`. Existing matching sources are reused. Keep registered source folders. Repeating a completed setup checks the installation without importing history again.

## Plugins only

For a plugins-only request, run `python3 -IB /path/to/rulepair-wiki/install.py --release` from the current main checkout. This leaves project settings unchanged and reads no chat history. Keep disabled installations and different marketplaces intact. Do not install extra runtimes, change global settings or request credentials as part of this guide.
