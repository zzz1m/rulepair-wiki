# RulePair Wiki

**Give Codex and Claude Code one project Wiki.** Turn conversations into source-linked Markdown. Keep the old version when a decision changes, and bring the current version into the next chat.

[简体中文](README.zh-CN.md) · [Download v0.1.0](https://github.com/zzz1m/rulepair-wiki/releases/tag/v0.1.0) · [Interactive setup guide](https://github.com/zzz1m/rulepair-wiki/releases/download/v0.1.0/RulePair-Wiki-Tour-en.html) · [Privacy](PRIVACY.md) · [MIT](LICENSE)

![RulePair Wiki setup guide showing the build command](docs/quickstart.en.png)

The installer adds a local plugin to each selected client. The compiler runs your signed-in `codex exec` or `claude -p`. No model downloads, separate API key, hosted Wiki account or always-on server. **Model work can use your plan or incur charges.** Reading the generated Wiki works offline.

## Try it

Use a Mac with Python 3.10+ (3.14+ for compressed histories) and a recent, signed-in client. Tested on macOS with Codex CLI 0.179.0 and Claude Code 2.1.316. The reader currently uses Chinese labels. Article text follows the conversation language.

```sh
git clone https://github.com/zzz1m/rulepair-wiki.git
cd rulepair-wiki
./wiki install both
./wiki check ~/my-project
```

Replace `~/my-project` with the exact folder where you run your clients. Use `./wiki install codex` or `./wiki install claude` for one client. Keep this checkout in place. Open a fresh session and review the plugin's two commands in Codex `/hooks`. Review changes again after updates. Restart Claude Code or reload its plugins. [Codex hooks](https://learn.chatgpt.com/docs/hooks) · [Claude Code hooks](https://code.claude.com/docs/en/hooks)

`check` counts eligible pairs locally. To compile the last 16 eligible pairs from **both** histories with Codex, run the following only if those excerpts may be processed by that client.

```sh
./wiki build ~/my-project --agent codex --organize --open
```

Choose `--agent claude` for Claude Code. Limit history to one source with `--source claude` or `--source codex`. Previously saved project notes remain shared. Control depth with `--last 32` or `--all`. The latter can be expensive. The history reader skips incomplete, duplicate, long or potentially sensitive turns. Unsupported formats can produce zero matches. A project with no prior history can start from the next turn.

## Keep learning

```sh
./wiki enable ~/my-project --auto
```

This turns on **both** recall and new-turn capture for this exact directory. In a new session, work normally. Before the next prompt, the plugin supplies up to two matching active notes as context. On completion, a short-lived worker processes the filtered pair with the originating client. The next client can use those notes once the worker finishes. A citation such as `[S0001]` opens the underlying evidence when pasted into the Wiki search box.

For manual updates use `./wiki enable ~/my-project` without `--auto`, then `./wiki sync ~/my-project`. Capture is still on and relevant excerpts can still be included in chats. To stop both, run `./wiki disable ~/my-project`. Stored files remain local.

| Task | Command |
| --- | --- |
| Check the queue, errors and location | `./wiki status ~/my-project` |
| Open the reader | `./wiki open ~/my-project` |
| Search active evidence locally | `./wiki search "release" ~/my-project` |
| Regroup headings using a chosen client | `./wiki organize ~/my-project --agent codex` |
| Rebuild the reader without inference | `./wiki render ~/my-project` |

## What makes it a Wiki?

1. The editor selects exact excerpts from completed turns. A user decision and an assistant's report have different authority. Every accepted excerpt must match its speaker's text.
2. When it finds a potential replacement, a separate request compares original wording. A supported edit links old and new evidence. The old note leaves recall and stays in the revision view.
3. The same local store powers both clients, the searchable HTML reader, a Markdown folder, `llms.txt` and `catalog.json`. No transcript files are written into the project. Use the generated outputs as read-only files. Rebuilding overwrites them.

A first release smoke test replayed real project turns through both installed CLIs. Codex read an earlier note and saved an updated version at turn completion. Claude Code received and cited the newer source on a later matching request. The original transcripts and answers are private. This checks the integration path. It does not establish an accuracy advantage over searching raw history.

## Boundaries

- Inference uses the named CLI's authentication and noninteractive defaults. Its effective model or settings can differ from your interactive session. The compiler turns off tool access and uses a temporary working directory. The normal chat runs with your existing settings.
- Up to eight turns per extraction request. A possible revision can require a second comparison. Organizing headings uses another call and may recheck pending edits. Recall uses local word matching. It can miss paraphrases, and models can miss or misclassify changes. Always check the original for important decisions.
- Every atomic batch is saved before continuing. If processing fails, check the client's login, quota and supported flags. Rerun the same import, or use `sync` for a queued turn. Check `status` before relying on a new note.
- Tested with local CLI plugins. No official marketplace listing, hosted service, dsh integration or continuous monitoring of files. Other machines and folders have separate stores.
- Run `python3 -IB tests/test_wiki.py` for offline regression tests. Contributions should use public or generated fixtures. Please keep personal histories out of issues and patches.
