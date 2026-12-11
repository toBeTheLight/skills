#!/usr/bin/env python3
"""把装配好的教程 HTML 改成「课程式」：课程首页 + 学习路径 + 每章课程头 + 阶段交接 + 结课标准。

全部内容来自 chapters.json，脚本里不写死任何主题、章节号或课时：

{
  "course": {
    "title": "教程标题",
    "lead": "一句话定位",
    "badge": "能力教程 · 零基础接手",
    "stages": [
      {"name": "第一阶段 · 建立心智", "sub": "……", "chapters": ["c0","c1"], "color": "#2563eb"}
    ],
    "finish": {
      "title": "结课标准",
      "intro": "走完这些章节，你应该能够……",
      "items": [{"title": "说清体系", "desc": "……", "where": "→ 第一阶段"}],
      "note": "有效期与已知缺口说明"
    }
  },
  "chapters": [{"id": "c0", "title": "……", "objective": "……", "duration": "15 分钟", "level": "入门"}]
}

缺省行为：没有 course 块时，用 chapters 生成单阶段路径；没有 finish 时不生成结课卡片——
宁可不写，也不套用别的教程的文案。

用法：python3 courseify.py <tutorial.html> --chapters chapters.json
"""
import argparse
import html
import json
import re
from pathlib import Path

DEFAULT_COLOR = "#2563eb"


def esc(s):
    return html.escape(str(s or ""))


def minutes(chapters):
    total = 0
    for c in chapters:
        m = re.match(r"\s*(\d+)", str(c.get("duration") or ""))
        if m:
            total += int(m.group(1))
    return total


def stages_of(spec):
    stages = (spec.get("course") or {}).get("stages") or []
    if stages:
        return stages
    ids = [c["id"] for c in spec.get("chapters") or []]
    return [{"id": "stage-1", "name": "全部章节", "sub": "", "chapters": ids, "color": DEFAULT_COLOR}]


def build_hero(spec, doc):
    course = spec.get("course") or {}
    chapters = spec.get("chapters") or []
    title = course.get("title") or spec.get("theme") or "能力教程"
    lead = course.get("lead") or ""
    badge = course.get("badge") or "能力教程"
    stages = stages_of(spec)
    mins = minutes(chapters)
    figs = len(re.findall(r"<svg\b", doc))
    exercises = len(re.findall(r'class="qa"', doc)) or len(re.findall(r'class="checkpoint"', doc))

    stat = [
        (len(chapters), "章节"),
        (len(stages), "学习阶段"),
        (f"~{round(mins / 60, 1)}" if mins else "—", "小时"),
        (figs, "张图"),
        (exercises, "个练习"),
    ]
    cells = "".join(f"<div><b>{v}</b><span>{k}</span></div>" for v, k in stat)
    lead_html = f'<p class="course-lead">{esc(lead)}</p>' if lead else ""
    first = chapters[0]["id"] if chapters else ""
    return f'''<div class="course-hero">
  <div class="course-badge">{esc(badge)}</div>
  <h1>{esc(title)}</h1>
  {lead_html}
  <div class="course-stats">{cells}</div>
  <div class="course-start"><a href="#{esc(first)}">从这里开始 →</a></div>
</div>'''


def build_stage_nav(spec):
    stages = stages_of(spec)
    if not (spec.get("course") or {}).get("stages"):
        return ""
    h = ['<nav class="stages">', '<div class="stages-title">学习路径 / LEARNING PATH</div>']
    for st in stages:
        chs = " · ".join(st.get("chapters") or [])
        color = st.get("color") or DEFAULT_COLOR
        sub = f'<span class="stage-sub">{esc(st.get("sub"))}</span>' if st.get("sub") else ""
        h.append(f'<div class="stage" style="--stage:{color}">'
                 f'<div class="stage-head"><span class="stage-dot"></span>'
                 f'<b>{esc(st.get("name"))}</b>{sub}</div>'
                 f'<div class="stage-chapters">{esc(chs)}</div></div>')
    h.append('</nav>')
    return "".join(h)


def courseify(doc, spec):
    chapters = spec.get("chapters") or []
    id_order = [c["id"] for c in chapters]
    idx = {cid: i + 1 for i, cid in enumerate(id_order)}
    stage_of = {}
    for st in stages_of(spec):
        for cid in st.get("chapters") or []:
            stage_of[cid] = st

    hero = build_hero(spec, doc) + build_stage_nav(spec)
    doc = re.sub(r"<header>.*?</header>\s*<nav class=\"toc\">.*?</nav>", hero, doc, count=1, flags=re.S)

    def decorate(m):
        cid = m.group(1)
        body = m.group(0)
        c = next((x for x in chapters if x.get("id") == cid), {})
        n = idx.get(cid, 0)
        dur = c.get("duration") or "—"
        level = c.get("level") or ""
        st = stage_of.get(cid) or {}
        stage_name = st.get("name") or ""
        obj_m = re.search(r'<div class="obj">(.*?)</div>', body, re.S)
        obj = obj_m.group(1) if obj_m else ""
        level_html = (f'<span class="lesson-level level-{esc(level)}">{esc(level)}</span>'
                      if level else "")
        stage_html = f'<span class="lesson-stage">{esc(stage_name)}</span>' if stage_name else ""
        head = (f'<div class="lesson-head">'
                f'<div class="lesson-num">第 {n} 章 <span>/ 共 {len(chapters)} 章</span></div>'
                f'<div class="lesson-meta">{stage_html}'
                f'<span class="lesson-dur">◷ {esc(dur)}</span>{level_html}</div>'
                f'<div class="lesson-goal"><b>学完这一章，你能：</b>{obj}</div>'
                f'</div>')
        body = re.sub(r'<div class="obj">.*?</div>', '', body, count=1, flags=re.S)
        body = re.sub(r'(<section id="' + cid + r'"><h2>.*?</h2>)',
                      lambda mm: mm.group(1) + head, body, count=1, flags=re.S)
        return body

    doc = re.sub(r'<section id="(c\d+)".*?</section>', decorate, doc, flags=re.S)

    # 阶段交接标记：只在定义了 stages 时插
    if (spec.get("course") or {}).get("stages"):
        for st in stages_of(spec):
            chs = st.get("chapters") or []
            if not chs:
                continue
            marker = (f'<div class="stage-break" style="--stage:{st.get("color") or DEFAULT_COLOR}">'
                      f'<span class="stage-break-line"></span>'
                      f'<span class="stage-break-label">{esc(st.get("name"))} · 完成</span>'
                      f'<span class="stage-break-line"></span></div>')
            doc = re.sub(r'(<section id="' + chs[-1] + r'".*?</section>)',
                         lambda mm, mk=marker: mm.group(1) + mk, doc, count=1, flags=re.S)

    finish = build_finish(spec)
    if finish:
        doc = doc.replace('  <footer>', finish + '\n  <footer>', 1)
    return doc


def build_finish(spec):
    f = (spec.get("course") or {}).get("finish")
    if not f:
        return ""
    items = "".join(
        f'<li><b>{esc(i.get("title"))}</b> — {esc(i.get("desc"))}'
        + (f' <span>{esc(i.get("where"))}</span>' if i.get("where") else "")
        + '</li>'
        for i in (f.get("items") or []))
    intro = f'<p>{esc(f.get("intro"))}</p>' if f.get("intro") else ""
    note = f'<p class="finish-note"><b>提醒：</b>{esc(f.get("note"))}</p>' if f.get("note") else ""
    return f'''<section id="course-end" class="course-finish">
  <div class="finish-badge">COURSE COMPLETE</div>
  <h2>{esc(f.get("title") or "结课标准")}</h2>
  {intro}
  <ul>{items}</ul>
  {note}
</section>'''


CSS = '''
/* ===== 课程式 UI（Course Widgets） ===== */
.course-hero { padding:8px 0 40px; border-bottom:3px solid var(--ink, #0b1120); margin-bottom:40px; }
.course-badge { display:inline-block; font:700 11px/1 ui-monospace,monospace; letter-spacing:1px;
  color:#fff; background:var(--blue, #2563eb); padding:7px 12px; border-radius:4px; margin-bottom:20px; }
.course-hero h1 { font-size:46px; margin:0 0 14px; }
.course-lead { font-size:18px; color:var(--ink-2, #334155); max-width:640px; line-height:1.7; margin:0 0 28px; }
.course-stats { display:flex; gap:36px; flex-wrap:wrap; }
.course-stats div { display:flex; flex-direction:column; }
.course-stats b { font-size:28px; line-height:1.1; color:var(--ink, #0b1120); }
.course-stats span { font-size:12px; color:var(--ink-3, #64748b); margin-top:4px; }
.course-start { margin-top:28px; }
.course-start a { display:inline-block; background:var(--blue, #2563eb); color:#fff; text-decoration:none;
  font-weight:700; font-size:15px; padding:11px 22px; border-radius:6px; }
.course-start a:hover { background:#1d4ed8; }

.stages { margin-bottom:56px; }
.stages-title { font:700 11px/1 ui-monospace,monospace; letter-spacing:1.5px;
  color:var(--ink-4, #5a6779); margin-bottom:16px; }
.stage { border-left:3px solid var(--stage); padding:10px 0 10px 16px; margin-bottom:10px; }
.stage-head { display:flex; align-items:baseline; gap:10px; flex-wrap:wrap; }
.stage-head b { font-size:15px; color:var(--ink, #0b1120); }
.stage-sub { font-size:13px; color:var(--ink-3, #64748b); }
.stage-dot { width:8px; height:8px; border-radius:50%; background:var(--stage); display:inline-block; }
.stage-chapters { font:12px/1.8 ui-monospace,monospace; color:var(--ink-4, #5a6779); margin-top:3px; letter-spacing:.3px; }

.lesson-head { margin:0 0 26px; padding:14px 18px; background:var(--wash, #f1f5f9); border-radius:6px; }
.lesson-num { font-size:13px; font-weight:700; color:var(--blue, #2563eb); margin-bottom:8px; }
.lesson-num span { color:var(--ink-4, #5a6779); font-weight:400; }
.lesson-meta { display:flex; gap:16px; align-items:center; flex-wrap:wrap; margin-bottom:10px; }
.lesson-stage { font-size:12px; color:var(--ink-3, #64748b); }
.lesson-dur { font-size:12px; color:var(--ink-3, #64748b); }
.lesson-level { font:600 11px/1.6 ui-monospace,monospace; padding:2px 9px; border-radius:4px;
  background:var(--wash, #f1f5f9); color:var(--blue, #2563eb); }
.lesson-goal { font-size:15px; color:var(--ink-2, #334155); border-left:3px solid var(--blue, #2563eb); padding-left:12px; }
.lesson-goal b { color:var(--ink, #0b1120); }

.stage-break { display:flex; align-items:center; gap:16px; margin:56px 0; }
.stage-break-line { flex:1; height:1px; background:var(--line, #e2e8f0); }
.stage-break-label { font:600 12px/1 ui-monospace,monospace; letter-spacing:.8px;
  color:var(--stage); padding:8px 14px; border:1px solid var(--stage); border-radius:20px; white-space:nowrap; }

.course-finish { margin-top:72px; padding:32px; background:var(--ink, #0b1120); color:#fff; border-radius:10px; }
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


def inject_css(doc):
    return doc.replace("</style>", CSS + "\n</style>", 1)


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
    print(f"课程化完成：{len(spec.get('chapters') or [])} 章 / {len(stages_of(spec))} 阶段")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
