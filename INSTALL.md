# Install RulePair Wiki with a coding agent

When the user asks to install RulePair Wiki, perform the steps below on their machine. Reply in their language. This guide covers installation and verification only.

## Scope

- Use the available Codex and Claude Code CLIs on macOS with Python 3.10+. A single client is enough. If the user names just one target, append `"codex"` or `"claude"` after `"--release"` in the argument list. Respect normal permission prompts.
- Use the current account. Keep the project untouched. Do not install prerequisites, request credentials, edit client config by hand, approve hooks, or change existing trust settings.
- Do not read chat history, run a model, import a project, or enable capture as part of installation.

## Install and verify

Run this in a local shell. It downloads a pinned installer to a temporary directory, checks its SHA-256 and runs it. If a download fails, retry from the same pinned source. Stop on a checksum mismatch.

```sh
python3 -IB - <<'PY'
import hashlib, pathlib, subprocess, sys, tempfile, urllib.request

url = "https://raw.githubusercontent.com/zzz1m/rulepair-wiki/8fffa98374fd03cd17b0e54ab352ee09d6204521/install.py"
expected = "f93b89a0528bb2c1056209463ffdfc67ed17c64af91fa4d68954f218c7e2fc5d"
with urllib.request.urlopen(url, timeout=30) as response:
    data = response.read(100000)
if hashlib.sha256(data).hexdigest() != expected:
    raise SystemExit("Installer checksum mismatch")
with tempfile.TemporaryDirectory() as tmp:
    script = pathlib.Path(tmp) / "install.py"
    script.write_bytes(data)
    subprocess.run([sys.executable, "-IB", str(script), "--release"], check=True)
PY
```

The installer verifies the published v0.1.0 ZIP, keeps a private copy at `~/.local/share/rulepair-wiki/0.1.0/` for new installs, and registers `rulepair-wiki@rulepair` through each client's plugin commands. It can reuse an existing matching local installation. It checks the marketplace, version, enabled status and installed files. Repeating the request will verify an existing installation. Preserve the source folder.

## Report the result

- Report which clients were installed or already present, the verified version, and any failures. A nonzero exit can mean partial success. Respect disabled plugins or a conflicting marketplace. Never remove or replace them to make the check pass.
- Ask the user to open a fresh session. In Codex, have them review RulePair Wiki's `UserPromptSubmit` and `Stop` in `/hooks` if needed. In Claude Code, restart or reload plugins. Verified installation alone does not prove that hooks have run.
- Installation leaves project settings unchanged. Offer the next request in the user's language, for example “Show me the RulePair Wiki status for this project.” Leave history import and automatic learning for a separate request. They can send excerpts to the chosen client's model provider and consume quota.
