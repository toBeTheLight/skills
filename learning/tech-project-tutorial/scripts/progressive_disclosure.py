#!/usr/bin/env python3
"""图文分工：已有图的章节，步骤卡片改为 details 折叠（默认收起）。

图负责「是什么」（顺序/职责/交接），details 负责「细节」（代码位置/失败/边界）——
summary 只放图里没有的代码位置；展开后才看机制细节。

用法：python3 progressive_disclosure.py <tutorial.html>
"""
import argparse
import re
from pathlib import Path

CSS = '''
/* 渐进披露：图讲顺序，details 讲细节 */
details.step { position:relative; margin:6px 0; padding:8px 0 8px 40px; border-left:1px solid var(--line); }
details.step:last-child { border-left-color:transparent; }
details.step::before { counter-increment:step; content:counter(step); position:absolute; left:-14px; top:9px;
  width:27px; height:27px; border-radius:50%; background:var(--paper); border:1.5px solid var(--blue);
  color:var(--blue); font:700 12px/24px ui-monospace,monospace; text-align:center; }
details.step > summary { cursor:pointer; list-style:none; font-size:15px; font-weight:700; color:var(--ink); }
details.step > summary::-webkit-details-marker { display:none; }
details.step > summary::after { content:"展开细节"; font:500 11px/1 ui-monospace,monospace;
  color:var(--ink-4); margin-left:10px; }
details.step[open] > summary::after { content:"收起"; }
details.step > summary:hover { color:var(--blue); }
details.step .step-loc { font-size:12.5px; margin:4px 0 0; }
details.step .step-body, details.step .step-fail, details.step .step-side { margin-top:8px; }
'''


def find_matching_div(s, start):
    """从 <div 的 start 位置起，找到它配对的 </div> 结束位置（含）"""
    depth = 0
    i = start
    while i < len(s):
        if s.startswith("<div", i):
            depth += 1
            i += 4
        elif s.startswith("</div>", i):
            depth -= 1
            i += 6
            if depth == 0:
                return i
        else:
            i += 1
    return -1


def convert_doc(doc):
    count = 0
    out = []
    pos = 0
    for sm in re.finditer(r'<section id="c\d+".*?</section>', doc, re.S):
        sec = sm.group(0)
        if "<figure>" not in sec or '<div class="step">' not in sec:
            continue
        local = []
        lpos = 0
        while True:
            i = sec.find('<div class="step">', lpos)
            if i < 0:
                local.append(sec[lpos:])
                break
            end = find_matching_div(sec, i)
            if end < 0:
                local.append(sec[lpos:])
                break
            inner = sec[i + len('<div class="step">'):end - len('</div>')]
            tm = re.search(r'<div class="step-title">(.*?)</div>', inner, re.S)
            lm = re.search(r'<div class="step-loc">(.*?)</div>', inner, re.S)
            if not tm:
                local.append(sec[lpos:end])
                lpos = end
                continue
            title = tm.group(1)
            loc = lm.group(1) if lm else ""
            rest = inner
            for mm in (tm, lm):
                if mm:
                    rest = rest.replace(mm.group(0), "", 1)
            local.append(sec[lpos:i])
            local.append(f'<details class="step"><summary>{title}</summary>'
                         + (f'<div class="step-loc">{loc}</div>' if loc else "")
                         + rest + "</details>")
            lpos = end
            count += 1
        new_sec = "".join(local)
        out.append(doc[pos:sm.start()])
        out.append(new_sec)
        pos = sm.end()
    out.append(doc[pos:])
    result = "".join(out)
    result = result.replace("</style>", CSS + "\n</style>", 1)
    return result, count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tutorial")
    p = Path(ap.parse_args().tutorial)
    doc = p.read_text(encoding="utf-8")
    new, n = convert_doc(doc)
    p.write_text(new, encoding="utf-8")
    print(f"折叠 {n} 张步骤卡片")


if __name__ == "__main__":
    main()
