# RulePair Wiki

For an explicit request to install this project, the standard project setup entry point is `setup.sh`. Save the user's original project folder before changing directories. Describe the initial import and automatic learning, then use `sh /path/to/rulepair-wiki/setup.sh "$project" --agent codex` in Codex or `--agent claude` in Claude Code. Keep the installer outside the user’s project tree. If you just cloned a fresh, unchanged copy inside the project, move only that new checkout to a temporary folder before setup. Do not move or remove existing folders. Return the verified client's status, the local Wiki link and whether automatic learning is on. Respect normal approvals, any narrower user scope and the user's hook trust settings. See [setup details](INSTALL.md).

Do not run setup for browsing or development requests. Tests in `tests/` run offline.
