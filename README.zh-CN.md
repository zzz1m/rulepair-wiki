# RulePair Wiki

**在 Codex 里纠正一次，让 Claude Code 也能查到最新决定。** 两个客户端共用一份可搜索的项目 Wiki。文章附原话、时间和版本，能查到某个要求后来是怎么改的。

[English](README.md) · [下载初版](https://github.com/zzz1m/rulepair-wiki/releases/tag/v0.1.0) · [手动安装导览](https://github.com/zzz1m/rulepair-wiki/releases/download/v0.1.0/RulePair-Wiki-Tour.html) · [隐私与数据](PRIVACY.md)

## 发一句话给 Agent 安装

在 Mac 上打开 **Codex 或 Claude Code**，复制下面这句话发给它。

```text
请用 Python 3 读取 https://raw.githubusercontent.com/zzz1m/rulepair-wiki/refs/heads/main/INSTALL.md 并按说明安装验证 RulePair Wiki。
```

[安装器](INSTALL.md) 会检测本机可用的客户端。只有一个就装一个，两个都有就一起装。装完会核对版本、启用状态和插件文件。重复发送会复查已有安装。**安装不会导入历史，也不会自动开启项目学习。**

需要终端能找到 Python 3.10 以上版本和至少一个客户端的命令行工具。按客户端提示授权联网和安装。装好后新开会话，在 Codex 的 `/hooks` 中按需审核 RulePair Wiki 的两条命令。Claude Code 重开会话或重新加载插件即可。

## 接着在项目里说

在项目根目录打开客户端，按需要选择一句发给它。

| 你想做什么 | 发给 Agent 的话 |
| --- | --- |
| 查看状态 | 帮我查看当前项目的 RulePair Wiki 状态。 |
| 生成第一份 Wiki | 用当前客户端把这个项目最近 16 轮可用对话整理成 RulePair Wiki，生成后打开。 |
| 持续学习 | 给当前项目开启 RulePair Wiki 自动更新。 |
| 暂停 | 关闭当前项目的 RulePair Wiki，保留已有笔记。 |

生成和更新 Wiki 时，筛选后的对话片段会交给已登录客户端的模型服务处理，**会消耗额度，可能计费**。无需额外下载模型或配置 API Key，生成后可离线阅读。

![安装和生成 Wiki 的步骤](docs/quickstart.png)

<details>
<summary><strong>手动安装和命令行用法</strong></summary>

实测 macOS、Codex CLI 0.179.0 和 Claude Code 2.1.316。读取压缩历史建议使用 Python 3.14 以上版本。

```sh
git clone https://github.com/zzz1m/rulepair-wiki.git
cd rulepair-wiki
./wiki install
./wiki check ~/my-project
```

把 `~/my-project` 换成你平时启动客户端的项目根目录。当前源码中的 `./wiki install` 会自动检测客户端。想指定一个客户端时，运行 `./wiki install codex` 或 `./wiki install claude`。原始 v0.1.0 压缩包默认安装两端。安装命令通过客户端注册这个本地仓库并安装插件，请保留源码目录。

在 Codex 新会话的 [`/hooks`](https://learn.chatgpt.com/docs/hooks) 核对 RulePair Wiki 的 `UserPromptSubmit` 和 `Stop` 命令。更新插件后如有提示请重新审核。Claude Code 重开会话或重新加载插件即可。首次只检查数量，不会调用模型。

**生成第一份 Wiki**。下面会把两个客户端最近合计 16 轮符合条件的交流，以及相关旧知识，交给已登录的 Codex 处理。

```sh
./wiki build ~/my-project --agent codex --organize --open
```

想用 Claude Code 整理就换成 `--agent claude`。可用 `--source codex` 或 `--source claude` 限定这次读取的历史。项目内已经整理的知识仍然共享。`--last 32` 可调整数量。大项目请先试小批量，再考虑 `--all`。

## 持续更新

```sh
./wiki enable ~/my-project --auto
```

只有启用的项目才会采集新对话。新提问到达时，插件在本机找出最多两条相关的当前知识，提供给客户端。回合结束后，插件调用本轮所在客户端整理对话，必要时再次调用模型核对修订。处理完成后，另一个客户端也可以查到。

如果只想自行选择整理时间，执行 `./wiki enable ~/my-project`，之后用 `./wiki sync ~/my-project` 处理队列。这种模式仍会采集新对话和提供相关知识。没有任何历史也可以从这里开始。

| 想做的事 | 命令 |
| --- | --- |
| 打开网页，按 ⌘ K 搜索原话或 [S0001] 这样的编号 | `./wiki open ~/my-project` |
| 查看当前状态、待处理轮次和文件位置 | `./wiki status ~/my-project` |
| 直接搜索有效知识 | `./wiki search "发布" ~/my-project` |
| 重新归纳目录 | `./wiki organize ~/my-project --agent codex` |
| 仅从已有数据重建网页和 Markdown | `./wiki render ~/my-project` |
| 停止采集与召回，保留已有文件 | `./wiki disable ~/my-project` |

</details>

## 如何判断它是否工作

1. 打开同一根目录的两个新会话。第一次对话结束后等 `status` 中的 `queue` 归零，并确认 `lastError` 为空。
2. 通过网页的「项目决定」「工作习惯」「修订记录」查看变化。点击正文的数字可回到原话。助手的旧汇报单独标明来源。
3. 在另一个客户端提出相关问题，要求附上引用。把编号粘进网页搜索框，即可核对来源。模型可能遗漏引用，也可能判错修订。

首版验证用真实历史问题重放。Codex 在回合结束后修改已有决定，Claude Code 在后续相关问题中只拿到新版并引用了它。这次验证说明两端能共享更新，尚未证明回答质量稳定优于直接查历史。

## 使用边界

- 每批最多 8 轮。长消息、敏感内容、多媒体、非主会话和无法确认完成的消息会被过滤。旧版或不同格式的历史索引可能无法读取。实时触发依赖客户端允许钩子运行。
- 只要出现疑似替换，可能增加一次模型请求。整理栏目也会增加调用。客户端模型、配额和登录行为受各自非交互模式影响。不会后台常驻运行。
- 模型或网络失败后重跑相同的导入会复用成功批次。实时失败可用 `sync` 重试。生成文件会被覆盖，请勿直接把修改写入生成文件。
- 资料保存在 `~/.rulepair-wiki/`，可读 HTML、Markdown、`catalog.json` 和 `llms.txt` 都含私人信息。请勿直接发布。项目目录和客户端所在机器必须相同。
- 这个版本只提供 Codex 与 Claude Code 本地插件。可运行 `python3 -IB tests/test_wiki.py` 和 `python3 -IB tests/test_install.py` 进行离线检查。

代码以 [MIT](LICENSE) 许可发布。
