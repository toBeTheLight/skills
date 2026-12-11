#!/usr/bin/env python3
"""按 figures.json 渲染章节里的图。

用法:
    python scripts/render_figures.py --base <教程目录>/sections --spec figures.json

figures.json:
{
  "figures": [
    {"file": "c0.html", "anchor": "FIG:c0", "type": "columns",
     "title": "……", "caption": "图 A1：回答……",
     "columns": [["栏名", "blue", ["要点", "要点"]], …]},

    {"file": "c2.html", "anchor": "FIG:c2", "type": "flow",
     "title": "……", "caption": "", "note": "失败：……", "kind": "wide",
     "nodes": [["标签", "副说明", "blue"], …]},

    {"file": "c3.html", "anchor": "FIG:c3", "type": "stack",
     "layers": [["左标签", "blue", "中间标题", "中间说明", "右标签", "blue"], …]}
  ]
}

落点规则（按优先级）：
1. 章节里有 `<!-- FIG:<anchor> -->` → 替换该注释；
2. 有空的 `<figure></figure>` → 替换第一个；
3. 否则替换该文件里第一个 `<figure>…</figure>`。
一个文件多张图时请用 anchor，或先放空的 figure 占位。

可选 type：flow / columns / stack / cards。
"""
import argparse
import json
import re
import sys
from pathlib import Path

import render_arch
import render_diagrams

BUILDERS = {
    "flow": render_diagrams.build,
    "columns": render_arch.build,
    "stack": render_arch.build,
    "cards": render_arch.build,
}


def apply_spec(base, spec, only=None):
    """base: 章节目录；spec: figures.json 的对象；only: 允许的 type 集合（单脚本调用时用）"""
    figures = spec.get("figures") or []
    done, missed = 0, []
    for i, fig in enumerate(figures, 1):
        t = fig.get("type")
        if only is not None and t not in only:
            continue
        path = base / fig["file"]
        if not path.exists():
            missed.append(f"{fig['file']}（文件不存在）")
            continue
        text = path.read_text(encoding="utf-8")
        html = BUILDERS[t](fig)
        anchor = fig.get("anchor")
        token = f"<!-- FIG:{anchor} -->" if anchor else ""
        if token and token in text:
            text = text.replace(token, html, 1)
        elif "<figure></figure>" in text:
            text = text.replace("<figure></figure>", html, 1)
        elif re.search(r"<figure>.*?</figure>", text, re.S):
            text = re.sub(r"<figure>.*?</figure>", lambda m: html, text, count=1, flags=re.S)
        else:
            missed.append(f"{fig['file']}（找不到图的落点）")
            continue
        path.write_text(text, encoding="utf-8")
        done += 1
    msg = f"渲染 {done} 张图"
    if missed:
        msg += "；未落位：" + "、".join(missed)
    return msg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="章节文件所在目录")
    ap.add_argument("--spec", required=True, help="figures.json")
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    print(apply_spec(Path(args.base), spec))
    return 0


if __name__ == "__main__":
    sys.exit(main())
