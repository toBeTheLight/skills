#!/usr/bin/env python3
"""按 Technical Blueprint 图元系统渲染教程中的流程图。

图元规格（来自 DESIGN-CONCEPT.md §3.4）：
- viewBox 宽固定 1000
- 节点 170×56, rx=6, 1.5px 描边, 浅底, 语义色
- 节点内主标签 16px 粗体(y+24), 副说明 14px(y+43)
- 箭头 1.5px + 实心三角, 节点间距 20
- 注释 14px 灰, 图底 y=H-16
- 图注 14px 灰字 + 左色条
"""
import argparse
import re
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


def flow(title, nodes, note="", kind="flow"):
    """nodes: [(label, sub, semantic_color)]
    kind: flow(≤5 横排) | wide(≤7 横排, 节点缩到 130)
    """
    n = len(nodes)
    bw = 130 if kind == "wide" else 170
    gap = 18
    start = 20
    total = start * 2 + bw * n + gap * (n - 1)
    H = 150 if note else 120
    k = 1000 / total
    # 等比放大到 1000 画布，但字号保持规范值（这正是系统做法：坐标适配画布，字号固定）
    def K(v):
        return round(v * k, 1)

    P = [
        f'<svg viewBox="0 0 1000 {H}" xmlns="http://www.w3.org/2000/svg">',
        '<defs><marker id="bpArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        'markerHeight="7" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" '
        'stroke="context-stroke" stroke-width="1.5"/></marker></defs>',
    ]
    # 标题左对齐，16px 粗体
    P.append(f'<text x="20" y="24" font-size="16" font-weight="700" fill="{INK}">{title}</text>')
    # 顶部细线（蓝图感）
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
        # 主标签 16px 粗体，限制在框内
        P.append(f'<text x="{x + 10}" y="{ybox + 21}" font-size="16" font-weight="700" fill="{stroke}">{label}</text>')
        # 副说明 14px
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
    cap = f'<figcaption>{title}流程图。回答"按顺序经过哪些节点、失败在哪一步"。</figcaption>'
    return "<figure>" + "".join(P) + cap + "</figure>"


# 11 张流程图的数据（从原图内容提取，语义色按 DESIGN-CONCEPT §3.1 分配）
FLOWS = [
    ("c12.html", "发布流水线", [
        ("收集工件", "选工件/聚合标识", "blue"),
        ("收集信息", "分支/颜色", "blue"),
        ("deployment", "tag→build→deploy", "amber"),
        ("publish", "Gated onlineState", "teal"),
    ], "失败：Jenkins 判 FAILURE/ABORTED；无显式 rollback，需人工重发或灰度回滚", "flow"),

    ("c5.html", "Runbook 1 · 新增功能", [
        ("判断落点", "内核/工作台/脚手架", "blue"),
        ("找入口", "按 c11 触发基线", "teal"),
        ("改代码", "走现行机制", "amber"),
        ("校验", "七步链一致", "green"),
    ], "", "flow"),

    ("c5.html", "Runbook 2 · 线上排障", [
        ("看现象", "404/425/标记失效", "red"),
        ("定位层", "标识/缓存/模块", "blue"),
        ("查日志", "timeline + APM", "teal"),
        ("修复", "按失败语义", "green"),
    ], "", "flow"),

    ("c5.html", "Runbook 3 · 发布回滚", [
        ("版本检查", "按依赖更新", "blue"),
        ("发 beta/rc", "各环境验证", "amber"),
        ("发布", "publish→E2E", "teal"),
        ("回滚", "上游优先+人工补偿", "red"),
    ], "", "flow"),

    ("c7.html", "标识 清单同步", [
        ("fs.watch", "读 ID_FILE_PATH", "teal"),
        ("diff", "新增/删除两类", "blue"),
        ("IPC 发消息", "update/remove-id", "blue"),
        ("内核接收", "dev IPC / prod 注册中心", "blue"),
        ("写三类缓存", "deepFreeze + emit", "violet"),
    ], "", "flow"),

    ("c7.html", "资源下载与清理", [
        ("fetchPath", "Promise 合并并发", "blue"),
        ("本地 temp", "access 命中即返", "teal"),
        ("共享 HTTP", "CACHE_MANAGER", "amber"),
        ("OSS 回退", "全失败返回 null", "red"),
        ("定时清理", "3天 + GC", "gray"),
    ], "", "flow"),

    ("c7.html", "shared 模块热更新", [
        ("标识 update", "过滤 own", "violet"),
        ("构建依赖图", "正反 DFS", "violet"),
        ("decache 三类", "反+自身+正", "blue"),
        ("预下载", "node bundle", "amber"),
        ("require", "moduleType 分支", "teal"),
    ], "", "flow"),

    ("c7.html", "worker 生命周期", [
        ("标识 变化", "比较 manifest", "blue"),
        ("单例 run", "每 标识 一个", "violet"),
        ("Task 执行", "Worker + Channel", "teal"),
        ("上报", "内存/日志 10s", "gray"),
        ("退避重启", "15s×min(retry,10)", "red"),
    ], "", "flow"),

    ("c7.html", "配置热更新", [
        ("配置中心 updated", "JSON.parse", "blue"),
        ("emit updated", "Namespace", "violet"),
        ("cache.set", "Manager", "teal"),
        ("getProperty", "读新值", "green"),
        ("失败重试", "5 分钟", "amber"),
    ], "", "flow"),

    ("c7.html", "实验与灰度变量", [
        ("识别 clientId", "query/header/cookie", "teal"),
        ("懒初始化", "拉全量缓存", "blue"),
        ("挂 请求上下文", "experiment API", "violet"),
        ("透传下游", "httpPassThrough", "green"),
    ], "", "flow"),

    ("c7.html", "标记完整链路", [
        ("读 x-color", "header/query/cookie", "teal"),
        ("写 tagValue", "请求上下文", "violet"),
        ("async hooks", "继承引用", "blue"),
        ("httpIntercept", "注入下游 header", "green"),
    ], "", "flow"),

    ("c13.html", "build 子流程", [
        ("watchRun", "增计数", "amber"),
        ("afterOptimize", "收集扩展标识", "blue"),
        ("done", "写 manifest", "teal"),
        ("ws 注册", "8200/scaffolds", "violet"),
        ("工作台接收", "RELOAD/HOT_UPDATE", "green"),
    ], "", "flow"),
]


def render_all(base):
    # 按章节分组，每章内按出现顺序替换
    from collections import defaultdict
    by_file = defaultdict(list)
    for item in FLOWS:
        by_file[item[0]].append(item)
    for fname, items in by_file.items():
        p = Path(base) / "sections" / fname
        s = p.read_text(encoding="utf-8")
        for _, title, nodes, note, kind in items:
            # 匹配该流程图的 figure（通过 figcaption 中 title 定位）
            pat = re.compile(r"<figure>(?:(?!</figure>).)*" + re.escape(title) + r"(?:(?!</figure>).)*?</figure>", re.S)
            new = flow(title, nodes, note, kind)
            s, cnt = pat.subn(new, s, count=1)
            if cnt == 0:
                print(f"  未匹配: {fname} / {title}")
        p.write_text(s, encoding="utf-8")
    print(f"重绘 {len(FLOWS)} 张流程图")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    render_all(ap.parse_args().base)
