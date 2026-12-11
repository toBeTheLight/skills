#!/usr/bin/env python3
"""流程图图元库：flow()。

只提供版式与图元，不内置任何项目的图数据。图数据由 figures.json 提供，
经 `scripts/render_figures.py` 渲染。

规格（Technical Blueprint）：
- viewBox 宽固定 1000
- 节点宽 170（wide 模式 130）、高 46、rx 6、1.5px 描边、浅底
- 节点内主标签 16px 粗体、副说明 14px
- 箭头 1.5px + 实心三角，节点间距 18
- 注释 14px，置于图底部
"""
import argparse
import json
from pathlib import Path

C = {
    "blue": ("#2563eb", "#eff6ff"),
    "teal": ("#0f766e", "#f0fdfa"),
    "amber": ("#b45309", "#fffbeb"),
    "violet": ("#6d28d9", "#f5f3ff"),
    "red": ("#b91c1c", "#fef2f2"),
    "green": ("#047857", "#ecfdf5"),
    "gray": ("#475569", "#f8fafc"),
}
INK = "#0b1120"
MUTED = "#64748b"
LINE = "#e2e8f0"
DEFAULT_CAPTION = "流程图。回答「按顺序经过哪些节点、失败在哪一步」。"


def flow(title, nodes, note="", kind="flow", caption=""):
    """nodes: [(label, sub, semantic_color)]
    kind: flow(≤5 横排) | wide(≤7 横排，节点缩到 130)
    """
    n = len(nodes)
    bw = 130 if kind == "wide" else 170
    gap = 18
    start = 20
    total = start * 2 + bw * n + gap * (n - 1)
    H = 150 if note else 120
    k = 1000 / total

    def K(v):
        return round(v * k, 1)

    P = [
        f'<svg viewBox="0 0 1000 {H}" xmlns="http://www.w3.org/2000/svg">',
        '<defs><marker id="bpArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        'markerHeight="7" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" '
        'stroke="context-stroke" stroke-width="1.5"/></marker></defs>',
    ]
    P.append(f'<text x="20" y="24" font-size="16" font-weight="700" fill="{INK}">{title}</text>')
    P.append(f'<line x1="20" y1="32" x2="980" y2="32" stroke="{LINE}" stroke-width="1"/>')

    ybox = 48
    for i, (label, sub, color) in enumerate(nodes):
        x = start + i * (bw + gap)
        x = K(x)
        w = K(bw)
        stroke, bg = C.get(color, C["gray"])
        P.append(
            f'<rect x="{x}" y="{ybox}" width="{w}" height="46" rx="6" '
            f'fill="{bg}" stroke="{stroke}" stroke-width="1.5"/>'
        )
        P.append(f'<text x="{x + 10}" y="{ybox + 21}" font-size="16" font-weight="700" fill="{stroke}">{label}</text>')
        if sub:
            P.append(f'<text x="{x + 10}" y="{ybox + 38}" font-size="14" fill="{MUTED}">{sub}</text>')
        if i < n - 1:
            x1 = K(x / k + bw)
            x2 = K(x / k + bw + gap)
            P.append(
                f'<line x1="{x1}" y1="{ybox + 23}" x2="{x2}" y2="{ybox + 23}" '
                f'stroke="{MUTED}" stroke-width="1.5" marker-end="url(#bpArrow)"/>'
            )
    if note:
        P.append(f'<text x="20" y="{H - 12}" font-size="14" fill="{C["red"][0]}">{note}</text>')
    P.append("</svg>")
    cap = f'<figcaption>{caption or DEFAULT_CAPTION}</figcaption>'
    return "<figure>" + "".join(P) + cap + "</figure>"


def build(spec):
    return flow(spec.get("title", ""), spec.get("nodes") or [], spec.get("note", ""),
                spec.get("kind", "flow"), spec.get("caption", ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="章节文件所在目录")
    ap.add_argument("--spec", required=True, help="figures.json")
    args = ap.parse_args()
    from render_figures import apply_spec
    print(apply_spec(Path(args.base), json.loads(Path(args.spec).read_text(encoding="utf-8")), {"flow"}))


if __name__ == "__main__":
    main()
