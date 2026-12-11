#!/usr/bin/env python3
"""按 chapters.json 把章节片段装配进教程模板。

用法:
    python scripts/assemble_tutorial.py --chapters <out>/chapters.json --sections <out>/sections \
        --out <out>/tutorial.html [--template assets/tutorial-template.html] \
        [--title "..."] [--audience "..."] [--sources "..."]

约定期望:
    chapters.json 形如 {"shape": "...", "chapters": [{"id","title","objective",...}]}
    每个章节对应 <sections>/<id>.html 片段（无内容章可写「本章无内容」）
"""
import argparse
import html
import json
from pathlib import Path

DEFAULT_TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "tutorial-template.html"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chapters", required=True)
    ap.add_argument("--sections", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    ap.add_argument("--title", default="能力教程")
    ap.add_argument("--audience", default="")
    ap.add_argument("--sources", default="")
    args = ap.parse_args()

    spec = json.loads(Path(args.chapters).read_text(encoding="utf-8"))
    chapters = spec.get("chapters") or []
    sections_dir = Path(args.sections)

    body, toc = [], []
    for c in chapters:
        cid = c["id"]
        title = html.escape(c.get("title") or cid)
        frag = sections_dir / f"{cid}.html"
        inner = frag.read_text(encoding="utf-8") if frag.exists() else "<p>本章无内容（缺少片段，需在 S3 补写并说明原因）</p>"
        obj = html.escape(c.get("objective", ""))
        obj_html = f'<div class="obj">{obj}</div>' if obj else ""
        body.append(f'<section id="{cid}"><h2>{title}</h2>{obj_html}\n{inner}\n</section>')
        toc.append(f'<li><a href="#{cid}">{title}</a></li>')

    tpl = Path(args.template).read_text(encoding="utf-8")
    out = (tpl
           .replace("{{TUTORIAL_TITLE}}", html.escape(args.title))
           .replace("{{AUDIENCE_AND_DEPTH}}", html.escape(args.audience))
           .replace("{{SOURCE_SUMMARY}}", html.escape(args.sources))
           .replace("{{TOC}}", "<ol>" + "".join(toc) + "</ol>")
           .replace("<!-- CHAPTERS -->", "\n".join(body)))

    Path(args.out).write_text(out, encoding="utf-8")
    print(f"written: {args.out}（{len(chapters)} 章，shape={spec.get('shape','?')}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
