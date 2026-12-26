"""A local, source-labelled project page until the first conversation yields a note."""

import hashlib
import html
import json
import re


def rulepair_checkout(folder):
    return (folder / "plugins/rulepair-wiki/plugin.json").is_file() and (
        folder / ".agents/plugins/marketplace.json"
    ).is_file()


def outline(root):
    from history import privacy, sensitive

    skip = {"node_modules", "vendor", "dist", "build", "target", "__pycache__"}
    names = []
    readme = None
    for item in root.iterdir():
        if (
            item.name.startswith(".")
            or item.name in skip
            or item.is_symlink()
            or sensitive.search(item.name)
            or len(item.name) > 80
            or not re.fullmatch(r"[\w .+-]+", item.name)
            or item.suffix.lower() in {".key", ".p12", ".pem", ".env", ".log"}
        ):
            continue
        if item.is_dir():
            if rulepair_checkout(item):
                continue
            names.append(privacy(item.name) + "/")
        elif item.is_file():
            names.append(privacy(item.name))
            if item.name.lower() in {"readme.md", "readme.txt", "readme.rst", "readme"}:
                readme = item
    lines = []
    if readme:
        with readme.open("rb") as stream:
            raw = stream.read(32768).decode("utf-8", errors="replace")
        fence = False
        first = True
        for text in raw.splitlines():
            text = text.strip()
            if text.startswith(("```", "~~~")):
                fence = not fence
                continue
            if (
                fence
                or not text
                or len(text) > 300
                or sensitive.search(text)
                or text.startswith(("<", "!", "|", "[", ">", "-", "*"))
            ):
                continue
            title = text.startswith("#")
            if title or first:
                text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text.lstrip("# "))
                if text and text != root.name:
                    lines.append(privacy(text))
                if not title:
                    first = False
            if len(lines) >= 7:
                break
    return dict(
        source=readme.name if readme else None,
        outline=lines,
        entries=sorted(names, key=lambda s: (not s.endswith("/"), s.casefold()))[:30],
    )


def write_starter(p, root):
    from render import md
    from storage import private, save

    folder = private(p / "Wiki")
    private(folder / "wiki")
    data = outline(root)
    zh = any(re.search(r"[\u3400-\u9fff]", x) for x in [root.name, *data["outline"]])
    label, tree, waiting, note = (
        (
            "项目概览",
            "顶层目录与文件",
            "暂无对话笔记",
            "这是本机项目快照。首次提取到可复用知识后，此页将显示带来源的 Wiki 文章。",
        )
        if zh
        else (
            "Project overview",
            "Top-level folders and files",
            "No conversation notes yet",
            "This local snapshot will give way to articles with sources as you work in this project.",
        )
    )
    parts = [(data["source"], data["outline"]), (tree, data["entries"])]
    esc = html.escape
    body = ""
    markdown = ["# " + md(root.name), "", md(note), ""]
    for title, items in parts:
        if not items:
            continue
        body += f"<section><h2>{esc(title)}</h2><ul>"
        body += "".join(f"<li>{esc(v)}</li>" for v in items) + "</ul></section>"
        markdown.extend(["## " + md(title), "", *["- " + md(v) for v in items], ""])
    page = f"""<!doctype html><html lang="{"zh-CN" if zh else "en"}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>{esc(root.name)} · RulePair Wiki</title>
<style>*{{box-sizing:border-box}}body{{background:#f6f7f2;color:#18312d;font:16px/1.6 system-ui,sans-serif;margin:0}}
main{{max-width:880px;margin:auto;padding:clamp(24px,6vw,72px) 24px;overflow-wrap:anywhere}}
header,small{{color:#116859;font-weight:700}}header{{border-bottom:1px solid #c3d3c9;padding-bottom:16px}}
h1{{font-size:clamp(32px,6vw,56px);letter-spacing:-.04em;line-height:1.1;margin:34px 0 8px}}p{{color:#48635c}}
section{{background:white;border-radius:16px;border:1px solid #d4dfd7;padding:22px 26px;margin-top:20px}}
h2{{font-size:19px;margin:0}}ul{{margin:10px 0 0;padding-left:20px}}li{{margin:4px 0}}li::marker{{color:#22826e}}
section:last-of-type ul{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,205px),1fr));gap:4px 24px}}
</style></head><body><main><header>RulePair Wiki　/　{label}</header>
<h1>{esc(root.name)}</h1><small>{waiting}</small><p>{note}</p>{body}</main></body></html>"""
    book = dict(
        schema=1,
        project=root.name,
        starter=data,
        notes=[],
        articles=[],
        sections=[],
        revisions=[],
        tally=dict(sourceTurns=0, selected=0, notes=0, topics=0, edits=0),
    )
    files = {
        "wiki/index.md": "\n".join(markdown),
        "catalog.json": json.dumps(book, ensure_ascii=False) + "\n",
        "llms.txt": "# " + md(root.name) + "\n\n- [Project overview](wiki/index.md)\n",
        "index.html": page,
    }
    for path, content in files.items():
        save(folder / path, content)
    save(
        folder / "SHA256SUMS",
        "".join(
            hashlib.sha256(text.encode()).hexdigest() + "  " + name + "\n"
            for name, text in sorted(files.items())
        ),
    )
