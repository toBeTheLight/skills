#!/usr/bin/env python3
"""教程结构校验：章节由 chapters.json 决定。

用法:
    python scripts/check_tutorial.py <tutorial.html> [--chapters chapters.json]

校验项:
1. chapters.json 存在且可解析；必选章 7 章齐全；id 唯一；总章数 7–14
2. 每章有 objective；除「本章无内容」外至少有 1 条 evidence
3. HTML 里存在每个章节锚点 id="cX"
4. 无未替换占位符（{{...}}、TODO、TBD）
5. 下钻规则：指标超阈值的章必须下钻；下钻章必须有子单元；未下钻章必须有 stopReason；深度 ≤5
6. 三件套（可选）：若提供，风险与坑 / 上手路径 / 未知项须齐全，未知项有查证位置
7. 类别强制：category ∈ deploy/schedule/config/alert/auth 的章必须下钻
8. SVG 图连线：line/path 的起止端点必须落在某个 rect 边界上；禁止零长度线
"""
import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED = {"c0", "c1", "c2", "c3", "c4", "c5", "c6"}
PLACEHOLDER = re.compile(r"\{\{[^}]+\}\}|\bTODO\b|\bTBD\b")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tutorial")
    ap.add_argument("--chapters", default=None)
    args = ap.parse_args()

    html_path = Path(args.tutorial)
    if not html_path.exists():
        print(f"教程不存在: {html_path}", file=sys.stderr)
        return 2

    ch_path = Path(args.chapters) if args.chapters else html_path.parent / "chapters.json"
    if not ch_path.exists():
        print(f"缺少章节配置: {ch_path}（章节必须由 coveragePlan 生成，不能写死）", file=sys.stderr)
        return 1

    try:
        spec = json.loads(ch_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"chapters.json 解析失败: {e}", file=sys.stderr)
        return 1

    chapters = spec.get("chapters") or []
    errors: list[str] = []

    ids = [c.get("id") for c in chapters]
    if len(ids) != len(set(ids)):
        errors.append("章节 id 重复")
    if not (7 <= len(chapters) <= 14):
        errors.append(f"章节数 {len(chapters)} 不在 7–14 范围")
    missing = REQUIRED - set(ids)
    if missing:
        errors.append(f"缺少必选章: {sorted(missing)}")

    for c in chapters:
        cid = c.get("id", "?")
        if not (c.get("objective") or "").strip():
            errors.append(f"{cid} 缺少 objective")
        ev = c.get("evidence") or []
        body = (c.get("body") or "").strip()
        if not ev and "本章无内容" not in body:
            errors.append(f"{cid} 没有证据引用（本章无内容需写明原因）")

        m = c.get("metrics") or {}
        over = ((m.get("steps") or 0) >= 4
                or (m.get("branches") or 0) >= 2
                or (m.get("callers") or 0) >= 2
                or (m.get("mechanisms") or 0) >= 1
                or m.get("deployable") is True)
        if over and not c.get("drilldown"):
            errors.append(f"{cid} 指标超阈值但未下钻")
        if c.get("drilldown") and not (c.get("subUnits") or []):
            errors.append(f"{cid} 标记下钻但没有子单元")
        if not c.get("drilldown") and not (c.get("stopReason") or "").strip():
            errors.append(f"{cid} 未下钻但缺少 stopReason")
        if (c.get("depth") or 1) > 5:
            errors.append(f"{cid} 深度 {c.get('depth')} 超过 5 层")

    tk = spec.get("pack") or {}
    if tk:
        for key, label in (("risks", "风险与坑"), ("path", "上手路径"), ("unknowns", "未知与待确认")):
            if not (tk.get(key) or []):
                errors.append(f"三件套缺少 {label}")
        for i, item in enumerate(tk.get("unknowns") or [], 1):
            if isinstance(item, dict):
                if not (item.get("question") or "").strip():
                    errors.append(f"未知项第 {i} 条缺少问题描述")
                if not (item.get("check") or "").strip():
                    errors.append(f"未知项第 {i} 条缺少查证位置")

    FORCED = {"deploy", "schedule", "config", "alert", "auth"}
    for c in chapters:
        cat = (c.get("category") or "").strip().lower()
        if cat in FORCED and not c.get("drilldown"):
            errors.append(f"{c.get('id', '?')} 属于 {cat} 类，必须展开")

    html = html_path.read_text(encoding="utf-8")
    for cid in ids:
        if not cid:
            continue
        if not re.search(r'id="%s"' % re.escape(cid), html):
            errors.append(f'HTML 缺少章节锚点 id="{cid}"')

    left = PLACEHOLDER.findall(html)
    if left:
        errors.append(f"未替换占位符: {sorted(set(left))[:5]}")

    # SVG 连线端点检查：line/path 的起止点必须落在某个 rect 边界上
    for si, svg in enumerate(re.findall(r"<svg\b.*?</svg>", html, re.S), 1):
        rects = [tuple(map(float, m)) for m in re.findall(
            r'<rect\s+x="([\d.]+)"\s+y="([\d.]+)"\s+width="([\d.]+)"\s+height="([\d.]+)"', svg)]

        def on_boundary(x, y):
            for rx, ry, rw, rh in rects:
                if abs(x - rx) < 1.5 or abs(x - (rx + rw)) < 1.5:
                    if ry - 1.5 <= y <= ry + rh + 1.5:
                        return True
                if abs(y - ry) < 1.5 or abs(y - (ry + rh)) < 1.5:
                    if rx - 1.5 <= x <= rx + rw + 1.5:
                        return True
            return False

        # 只校验带 marker-end 的连线；无箭头的 line 是装饰线（分隔线/网格），不是流程连线
        for line_tag in re.findall(r'<line\b[^>]*>', svg):
            if "marker-end" not in line_tag:
                continue
            coords = re.search(
                r'x1="([\d.]+)"\s+y1="([\d.]+)"\s+x2="([\d.]+)"\s+y2="([\d.]+)"', line_tag)
            if not coords:
                continue
            x1, y1, x2, y2 = map(float, coords.groups())
            if x1 == x2 and y1 == y2:
                errors.append(f"图{si} 存在零长度连线 ({x1},{y1})")
            elif not (on_boundary(x1, y1) and on_boundary(x2, y2)):
                errors.append(f"图{si} 连线端点未贴合节点边界: ({x1},{y1})->({x2},{y2})")

        # marker-end 的 path（折线），跳过 <defs> 里的箭头定义（无 marker-end）
        for d in re.findall(r'<path\s+d="([^"]+)"[^>]*marker-end', svg):
            pts = [(float(x), float(y)) for x, y in re.findall(r'[ML]([\d.]+)\s+([\d.]+)', d)]
            if len(pts) < 2:
                continue
            if pts[0] == pts[-1]:
                errors.append(f"图{si} 存在零长度折线: {d[:40]}")
            elif not (on_boundary(*pts[0]) and on_boundary(*pts[-1])):
                errors.append(f"图{si} 折线端点未贴合节点边界: {d[:50]}")

    if errors:
        print("教程结构校验未通过：", file=sys.stderr)
        for e in errors:
            print(f"- {e}", file=sys.stderr)
        return 1

    print(f"通过：{len(chapters)} 章（shape={spec.get('shape', '?')}），必选 7 章齐全，证据引用完整")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
