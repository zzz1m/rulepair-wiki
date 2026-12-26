# RulePair Wiki

This plugin shares a source-linked local Wiki between Codex and Claude Code. It requires Python 3.10+ on macOS or Linux. Install from the [repository](https://github.com/zzz1m/rulepair-wiki) and enable only the exact folders you intend to share between clients.

Without activation the hooks do nothing. After activation, UserPromptSubmit looks up at most two current notes and Stop queues a filtered text pair. An explicit `enable --auto` also processes each pair through the originating signed-in CLI, consuming quota. Possible revisions can trigger an additional comparison of the original excerpts. The other client can then see matching notes. Use `disable` to stop collection. Current turns, old answers and generated summaries can contain private data or errors. Never publish the private storage directory.
