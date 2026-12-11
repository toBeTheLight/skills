#!/usr/bin/env python3
"""架构图图元库：columns / stack / cards。

只提供图元与版式，不内置任何项目的图数据。图数据由 figures.json 提供，
经 `scripts/render_figures.py` 渲染。

用法（作为库）:
    from render_arch import columns, stack, cards
    html = columns("标题", [("左栏","blue",["要点一","要点二"]), ...], "图注")

用法（作为命令，单文件）:
    python render_arch.py --base <章节目录> --spec figures.json
"""
import argparse
import json
import re
from pathlib import Path

C = {
    "blue": "#2563eb", "teal": "#0f766e", "amber": "#b45309",
    "violet": "#6d28d9", "red": "#b91c1c", "green": "#047857",
}
WASH = {
    "blue": "#eff6ff", "teal": "#f0fdfa", "amber": "#fffbeb",
    "violet": "#f5f3ff", "red": "#fef2f2", "green": "#ecfdf5",
}
INK = "#0b1120"
INK2 = "#334155"
MUTED = "#64748b"
LINE = "#e2e8f0"
_mid = [0]


def marker():
    _mid[0] += 1
    return f"a{_mid[0]}", (
        f'<marker id="a{_mid[0]}" viewBox="0 0 10 10" refX="9" refY="5" '
        f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M1 1L9 5L1 9" fill="none" stroke="context-stroke" '
        f'stroke-width="1.5"/></marker>'
    )


def wrap(title, body, h, caption, defs=""):
    return ('<figure><svg viewBox="0 0 1000 ' + str(h) + '" xmlns="http://www.w3.org/2000/svg">'
            + '<defs>' + defs + '</defs>'
            + f'<text x="24" y="30" font-size="17" font-weight="700" fill="{INK}">{title}</text>'
            + f'<line x1="24" y1="40" x2="976" y2="40" stroke="{LINE}" stroke-width="1"/>'
            + body + '</svg>'
            + f'<figcaption>{caption}</figcaption></figure>')


def columns(title, cols, caption):
    """cols: [(标题, 色, [要点...])] — 等宽分栏"""
    n = len(cols)
    gap = 20
    x0 = 24
    w = (1000 - 2 * x0 - gap * (n - 1)) / n
    top = 64
    maxlines = max(len(c[2]) for c in cols)
    h = top + 40 + maxlines * 30 + 30
    P = []
    for i, (name, color, points) in enumerate(cols):
        x = x0 + i * (w + gap)
        P.append(f'<rect x="{x:.1f}" y="{top}" width="{w:.1f}" height="{h - top - 20}" rx="8" '
                 f'fill="{WASH[color]}" stroke="{C[color]}" stroke-width="1.5"/>')
        P.append(f'<text x="{x + 18:.1f}" y="{top + 30}" font-size="17" font-weight="700" '
                 f'fill="{C[color]}">{name}</text>')
        for j, pt in enumerate(points):
            y = top + 62 + j * 30
            P.append(f'<text x="{x + 18:.1f}" y="{y}" font-size="14" fill="{INK2}">{pt}</text>')
    return wrap(title, "".join(P), h, caption)


def stack(title, layers, caption):
    """layers: [(左标签, 左色, 中间块标题, 中间块说明, 右标签, 右色)] — 分层，自上而下用箭头串起"""
    top = 62
    n = len(layers)
    rowh = 56
    gap = 12
    h = top + n * (rowh + gap) + 16
    mid, defs = marker()
    P = [f'<line x1="24" y1="40" x2="976" y2="40" stroke="{LINE}" stroke-width="1"/>']
    for i, L in enumerate(layers):
        y = top + i * (rowh + gap)
        left, lc, ctitle, csub, right, rc = L
        P.append(f'<rect x="24" y="{y}" width="190" height="{rowh}" rx="8" '
                 f'fill="{WASH[lc]}" stroke="{C[lc]}" stroke-width="1.5"/>')
        P.append(f'<text x="38" y="{y + 24}" font-size="15" font-weight="700" fill="{C[lc]}">{left}</text>')
        if ctitle:
            P.append(f'<rect x="234" y="{y}" width="532" height="{rowh}" rx="8" '
                     f'fill="#f8fafc" stroke="{LINE}" stroke-width="1"/>')
            P.append(f'<text x="248" y="{y + 24}" font-size="15" font-weight="700" fill="{INK}">{ctitle}</text>')
            if csub:
                P.append(f'<text x="248" y="{y + 44}" font-size="14" fill="{MUTED}">{csub}</text>')
        if right:
            P.append(f'<rect x="786" y="{y}" width="190" height="{rowh}" rx="8" '
                     f'fill="{WASH[rc]}" stroke="{C[rc]}" stroke-width="1.5"/>')
            P.append(f'<text x="800" y="{y + 24}" font-size="15" font-weight="700" fill="{C[rc]}">{right}</text>')
        if i < n - 1 and ctitle:
            y2 = y + rowh + gap
            P.append(f'<line x1="500" y1="{y + rowh}" x2="500" y2="{y2}" '
                     f'stroke="{MUTED}" stroke-width="1.5" marker-end="url(#{mid})"/>')
    return wrap(title, "".join(P), h, caption, defs)


def cards(title, items, caption):
    """items: [(标题, 色, [要点...])] — 并列卡片，与 columns 同版式、语义更轻"""
    return columns(title, items, caption)


BUILDERS = {"columns": columns, "stack": stack, "cards": cards}


def build(spec):
    """spec: {"type":"columns|stack|cards", "title", "caption", "columns"|"layers", ...}"""
    t = spec.get("type")
    if t not in BUILDERS:
        raise ValueError(f"render_arch 不支持 type={t}")
    body = spec.get("columns") or spec.get("items") or spec.get("layers")
    return BUILDERS[t](spec.get("title", ""), body, spec.get("caption", ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="章节文件所在目录")
    ap.add_argument("--spec", required=True, help="figures.json")
    args = ap.parse_args()
    from render_figures import apply_spec
    print(apply_spec(Path(args.base), json.loads(Path(args.spec).read_text(encoding="utf-8")),
                     {"columns", "stack", "cards"}))


if __name__ == "__main__":
    main()
