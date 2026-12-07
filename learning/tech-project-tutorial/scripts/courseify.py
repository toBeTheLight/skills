#!/usr/bin/env python3
"""把教程 HTML 改造成"课程式"：阶段导航 + 进度 + 每章课时/目标/小结 + 章末导航 + 结课标准。

用法：python3 courseify.py <tutorial.html> --chapters chapters.json
"""
import argparse
import json
import re
from pathlib import Path

# 四个学习阶段（按认知顺序重新分组，不改章节内容）
STAGES = [
    {"id": "stage-1", "name": "第一阶段 · 建立心智", "sub": "先看懂 它是什么、三块拼图怎么协作",
     "chapters": ["c0", "c1", "c2", "c3"], "color": "#2563eb"},
    {"id": "stage-2", "name": "第二阶段 · 深入三块", "sub": "逐块拆开内核、工作台、脚手架的机制",
     "chapters": ["c7", "c12", "c13"], "color": "#0f766e"},
    {"id": "stage-3", "name": "第三阶段 · 横切对照", "sub": "契约、依赖、可观测、入口——把三块串起来",
     "chapters": ["c14", "c9", "c10", "c11"], "color": "#b45309"},
    {"id": "stage-4", "name": "第四阶段 · 上手实操", "sub": "决策取舍、runbook、结课练习",
     "chapters": ["c4", "c5", "c6"], "color": "#6d28d9"},
]

# 每章的课时与难度（课程化元数据）
META = {
    "c0": ("15 分钟", "入门"), "c1": ("8 分钟", "入门"), "c2": ("20 分钟", "核心"),
    "c3": ("10 分钟", "入门"), "c7": ("35 分钟", "核心"), "c12": ("20 分钟", "核心"),
    "c13": ("20 分钟", "核心"), "c14": ("15 分钟", "进阶"), "c9": ("15 分钟", "进阶"),
    "c10": ("18 分钟", "进阶"), "c11": ("12 分钟", "查阅"), "c4": ("15 分钟", "进阶"),
    "c5": ("20 分钟", "实操"), "c6": ("25 分钟", "结课"),
}


def build_hero(chapters):
    mins = sum(int(META[c["id"]][0].split()[0]) for c in chapters)
    hours = round(mins / 60, 1)
    h = f'''<div class="course-hero">
  <div class="course-badge">能力教程 · 零基础接手</div>
  <h1>示例前端体系</h1>
  <p class="course-lead">从「这是什么」到「能独立改代码」，跟着一条路径走完 示例系统 的三块拼图：内核、工作台、脚手架。</p>
  <div class="course-stats">
    <div><b>14</b><span>章节</span></div>
    <div><b>4</b><span>学习阶段</span></div>
    <div><b>~{hours}</b><span>小时</span></div>
    <div><b>25</b><span>张图</span></div>
    <div><b>6</b><span>结课练习</span></div>
  </div>
  <div class="course-start"><a href="#c0">从这里开始 →</a></div>
</div>'''
    return h


def build_stage_nav():
    h = ['<nav class="stages">', '<div class="stages-title">学习路径 / LEARNING PATH</div>']
    for st in STAGES:
        chs = " · ".join(st["chapters"])
        h.append(f'<div class="stage" style="--stage:{st["color"]}">'
                 f'<div class="stage-head"><span class="stage-dot"></span>'
                 f'<b>{st["name"]}</b><span class="stage-sub">{st["sub"]}</span></div>'
                 f'<div class="stage-chapters">{chs}</div></div>')
    h.append('</nav>')
    return "".join(h)


def courseify(doc, spec):
    chapters = spec["chapters"]
    id_order = [c["id"] for c in chapters]
    title_map = {c["id"]: c["title"] for c in chapters}
    idx = {cid: i + 1 for i, cid in enumerate(id_order)}

    # 1. 替换 header + 目录为课程首页 + 学习路径
    hero = build_hero(chapters) + build_stage_nav()
    doc = re.sub(r"<header>.*?</header>\s*<nav class=\"toc\">.*?</nav>", hero, doc, count=1, flags=re.S)

    # 2. 每章：注入课程头（章节号/阶段/课时/难度/学完你能）+ 章末导航
    def decorate(m):
        cid = m.group(1)
        body = m.group(0)
        n = idx.get(cid, 0)
        dur, level = META.get(cid, ("—", "—"))
        stage = next((s for s in STAGES if cid in s["chapters"]), None)
        stage_name = stage["name"] if stage else ""
        obj_m = re.search(r'<div class="obj">(.*?)</div>', body, re.S)
        obj = obj_m.group(1) if obj_m else ""
        head = (f'<div class="lesson-head">'
                f'<div class="lesson-num">第 {n} 章 <span>/ 共 {len(chapters)} 章</span></div>'
                f'<div class="lesson-meta"><span class="lesson-stage">{stage_name}</span>'
                f'<span class="lesson-dur">◷ {dur}</span>'
                f'<span class="lesson-level level-{level}">{level}</span></div>'
                f'<div class="lesson-goal"><b>学完这一章，你能：</b>{obj}</div>'
                f'</div>')
        # 移除原 obj，改为 lesson-head
        body = re.sub(r'<div class="obj">.*?</div>', '', body, count=1, flags=re.S)
        body = re.sub(r'(<section id="' + cid + r'"><h2>.*?</h2>)',
                      lambda mm: mm.group(1) + head, body, count=1, flags=re.S)

        # 章末导航
        prev_id = id_order[n - 2] if n > 1 else None
        next_id = id_order[n] if n < len(chapters) else None
        nav = ['<div class="lesson-nav">']
        if prev_id:
            nav.append(f'<a class="prev" href="#{prev_id}">← 上一章 · {title_map[prev_id]}</a>')
        else:
            nav.append('<span></span>')
        if next_id:
            nav.append(f'<a class="next" href="#{next_id}">下一章 · {title_map[next_id]} →</a>')
        else:
            nav.append('<a class="next" href="#course-end">完成课程 →</a>')
        nav.append('</div>')
        return body + "".join(nav)

    doc = re.sub(r'<section id="(c\d+)".*?</section>', decorate, doc, flags=re.S)

    # 3. 结课标准
    finish = '''<section id="course-end" class="course-finish">
  <div class="finish-badge">COURSE COMPLETE</div>
  <h2>结课标准</h2>
  <p>走完这 14 章，你应该能够独立做到下面四件事。任一项卡住，回到对应章节重看那张图：</p>
  <ul>
    <li><b>说清体系</b> — 画出三块拼图，讲出谁调用谁、产物怎么传递 <span>→ 第一阶段</span></li>
    <li><b>定位机制</b> — 给一个现象，判断落在外核的哪一层、工作台的哪个 manager、脚手架的哪个阶段 <span>→ 第二、三阶段</span></li>
    <li><b>独立操作</b> — 按入口索引找到入口，完成新增功能/排障/发布回滚 <span>→ c5 Runbook</span></li>
    <li><b>通过自测</b> — 完成 6 个练习，每题能给出包/类/字段级答案并说明理由与代价 <span>→ c6</span></li>
  </ul>
  <p class="finish-note"><b>提醒：</b>本教程基于 master <commit>（2024-10-21）；入口索引是一次性快照。线上 wiki 的 若干页图未取到，架构材料仍有缺口。</p>
</section>'''
    doc = doc.replace('  <footer>', finish + '\n  <footer>', 1)
    return doc


def inject_css(doc):
    css = '''
/* ===== 课程式 UI（Course Widgets） ===== */
.course-hero { padding:8px 0 40px; border-bottom:3px solid var(--ink); margin-bottom:40px; }
.course-badge { display:inline-block; font:700 11px/1 ui-monospace,monospace; letter-spacing:1px;
  color:#fff; background:var(--blue); padding:7px 12px; border-radius:4px; margin-bottom:20px; }
.course-hero h1 { font-size:46px; margin:0 0 14px; }
.course-lead { font-size:18px; color:var(--ink-2); max-width:640px; line-height:1.7; margin:0 0 28px; }
.course-stats { display:flex; gap:36px; flex-wrap:wrap; }
.course-stats div { display:flex; flex-direction:column; }
.course-stats b { font-size:28px; line-height:1.1; color:var(--ink); }
.course-stats span { font-size:12px; color:var(--ink-3); margin-top:4px; }
.course-start { margin-top:28px; }
.course-start a { display:inline-block; background:var(--blue); color:#fff; text-decoration:none;
  font-weight:700; font-size:15px; padding:11px 22px; border-radius:6px; }
.course-start a:hover { background:#1d4ed8; }

.stages { margin-bottom:56px; }
.stages-title { font:700 11px/1 ui-monospace,monospace; letter-spacing:1.5px;
  color:var(--ink-4); margin-bottom:16px; }
.stage { border-left:3px solid var(--stage); padding:10px 0 10px 16px; margin-bottom:10px; }
.stage-head { display:flex; align-items:baseline; gap:10px; flex-wrap:wrap; }
.stage-head b { font-size:15px; color:var(--ink); }
.stage-sub { font-size:13px; color:var(--ink-3); }
.stage-dot { width:8px; height:8px; border-radius:50%; background:var(--stage); display:inline-block; }
.stage-chapters { font:12px/1.8 ui-monospace,monospace; color:var(--ink-4); margin-top:3px; letter-spacing:.3px; }

.lesson-head { margin:0 0 26px; padding:14px 18px; background:var(--wash); border-radius:6px; }
.lesson-num { font-size:13px; font-weight:700; color:var(--blue); margin-bottom:8px; }
.lesson-num span { color:var(--ink-4); font-weight:400; }
.lesson-meta { display:flex; gap:16px; align-items:center; flex-wrap:wrap; margin-bottom:10px; }
.lesson-stage { font-size:12px; color:var(--ink-3); }
.lesson-dur { font-size:12px; color:var(--ink-3); }
.lesson-level { font:600 11px/1.6 ui-monospace,monospace; padding:2px 9px; border-radius:4px; }
.lesson-level-入门 { background:#eff6ff; color:#2563eb; }
.lesson-level-核心 { background:#f0fdfa; color:#0f766e; }
.lesson-level-进阶 { background:#fffbeb; color:#b45309; }
.lesson-level-查阅 { background:#f5f3ff; color:#6d28d9; }
.lesson-level-实操 { background:#ecfdf5; color:#047857; }
.lesson-level-结课 { background:#fef2f2; color:#b91c1c; }
.lesson-goal { font-size:15px; color:var(--ink-2); border-left:3px solid var(--blue); padding-left:12px; }
.lesson-goal b { color:var(--ink); }

.lesson-nav { display:flex; justify-content:space-between; gap:20px; margin-top:48px;
  padding-top:20px; border-top:1px solid var(--line); }
.lesson-nav a { text-decoration:none; font-size:14px; font-weight:600; padding:10px 16px;
  border-radius:6px; }
.lesson-nav .prev { color:var(--ink-2); background:var(--wash); }
.lesson-nav .next { color:#fff; background:var(--blue); margin-left:auto; }
.lesson-nav a:hover { opacity:.85; }

.course-finish { margin-top:72px; padding:32px; background:var(--ink); color:#fff; border-radius:10px; }
.course-finish h2 { color:#fff; font-size:28px; margin:10px 0 14px; }
.course-finish h2::before { display:none; }
.course-finish p { color:#cbd5e1; }
.course-finish ul { list-style:none; padding:0; margin:20px 0; }
.course-finish li { padding:12px 0 12px 24px; border-bottom:1px solid #334155; position:relative; color:#e2e8f0; }
.course-finish li::before { content:"✓"; position:absolute; left:0; color:#34d399; font-weight:700; }
.course-finish li span { color:#94a3b8; font-size:13px; margin-left:8px; }
.finish-badge { font:700 11px/1 ui-monospace,monospace; letter-spacing:1.5px; color:#93c5fd; }
.finish-note { font-size:13px; color:#94a3b8; margin-top:20px; }
'''
    return doc.replace("</style>", css + "\n</style>", 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tutorial")
    ap.add_argument("--chapters", default="chapters.json")
    args = ap.parse_args()
    spec = json.loads(Path(args.chapters).read_text(encoding="utf-8"))
    p = Path(args.tutorial)
    doc = p.read_text(encoding="utf-8")
    doc = courseify(doc, spec)
    doc = inject_css(doc)
    p.write_text(doc, encoding="utf-8")
    print("课程化完成：4 阶段 / 14 章 / 章末导航 / 结课标准")


if __name__ == "__main__":
    main()
