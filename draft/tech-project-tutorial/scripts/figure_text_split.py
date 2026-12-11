#!/usr/bin/env python3
"""图文分工（真正去重）：有图的章节，删掉重复的"做什么"卡片，只保留图讲不了的信息。

设计原则：
- 图负责「是什么」：顺序、职责、交接 —— 已完整表达，不再用文字复述
- 图下只保留「失败与边界」紧凑表：每步一行 = 步骤 | 代码位置 | 失败/边界
- step-body（"做什么"）是图的重复，直接删除

用法：python3 figure_text_split.py <tutorial.html>
"""
import argparse
import html
import re
from pathlib import Path

CSS = '''
/* 图文分工：图下只留「失败与边界」表，不复述图里已有的流程 */
.edge-table { margin:20px 0 24px; font-size:13.5px; }
.edge-table thead th { font:600 11px/1.6 ui-monospace,monospace; letter-spacing:.5px;
  color:var(--ink-3); border-bottom:1px solid var(--line); padding:6px 10px; }
.edge-table td { padding:8px 10px; vertical-align:top; }
.edge-table td:first-child { width:38%; font:12px/1.6 ui-monospace,monospace; color:var(--code-loc); }
.edge-table td:last-child { color:var(--ink-2); }
.edge-table td:last-child { color:var(--ink-2); }
'''


def edge_rows(details_blocks):
    """从 details 卡片提取：步骤名 / 代码位置 / 失败与边界（丢弃 step-body）"""
    rows = []
    for d in details_blocks:
        tm = re.search(r'<summary>(.*?)</summary>', d, re.S)
        lm = re.search(r'<div class="step-loc">(.*?)</div>', d, re.S)
        fm = re.search(r'<div class="step-fail">(.*?)</div>', d, re.S)
        sm = re.search(r'<div class="step-side">(.*?)</div>', d, re.S)
        if not tm:
            continue
        title = html.unescape(re.sub(r'<[^>]+>', '', tm.group(1))).strip()
        loc = html.unescape(re.sub(r'<[^>]+>', '', lm.group(1))).strip() if lm else "—"
        fail = html.unescape(re.sub(r'<[^>]+>', '', fm.group(1))).strip() if fm else ""
        side = html.unescape(re.sub(r'<[^>]+>', '', sm.group(1))).strip() if sm else ""
        # 只保留失败——副作用/输出是图的隐含语义，不重复写
        fail = re.sub(r'^失败[：:]\s*', '', fail)
        # 没有失败信息的步骤不进表：表的存在意义就是列失败，空行是噪音
        if not fail:
            continue
        rows.append((title, loc if loc != "—" else "—", fail))
    return rows


def convert(doc):
    count = 0
    out = []
    pos = 0
    for sm in re.finditer(r'<section id="c\d+".*?</section>', doc, re.S):
        sec = sm.group(0)
        if '<details class="step">' not in sec:
            continue
        # 找所有 details.step 块（配对）
        blocks = re.findall(r'<details class="step">.*?</details>', sec, re.S)
        if not blocks:
            continue
        rows = edge_rows(blocks)
        # 用表格替换第一个 details 块，删除其余所有 details 块
        first = sec.find(blocks[0])
        if rows:
            table = ('<table class="edge-table"><thead><tr><th>代码位置</th><th>失败行为</th></tr></thead><tbody>'
                     + "".join(f'<tr><td>{l}</td><td>{e}</td></tr>' for t, l, e in rows)
                     + '</tbody></table>')
            new_sec = sec[:first] + table + sec[first + len(blocks[0]):]
        else:
            # 整张表都会是空的——直接删掉所有卡片，不生成表
            new_sec = sec[:first] + sec[first + len(blocks[0]):]
        for b in blocks[1:]:
            new_sec = new_sec.replace(b, "", 1)
        # 清理包裹的 <div class="steps">...</div>（如果空了）
        new_sec = re.sub(r'<div class="steps">\s*</div>', '', new_sec)
        # 删掉"图下按步骤折叠了…"这类旧引导语
        new_sec = re.sub(r'<p[^>]*>图下按步骤折叠了[^<]*</p>', '', new_sec)
        out.append(doc[pos:sm.start()])
        out.append(new_sec)
        pos = sm.end()
        count += 1
    out.append(doc[pos:])
    result = "".join(out)
    result = result.replace("</style>", CSS + "\n</style>", 1)
    return result, count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tutorial")
    p = Path(ap.parse_args().tutorial)
    doc = p.read_text(encoding="utf-8")
    new, n = convert(doc)
    p.write_text(new, encoding="utf-8")
    print(f"图文分工：{n} 节，步骤卡片 → 失败与边界表")


if __name__ == "__main__":
    main()
