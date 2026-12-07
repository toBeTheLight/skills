#!/usr/bin/env python3
"""架构图渲染器 — 统一布局原型与视觉规格。

原型：
1. columns(): 三栏对照（三块拼图/职责/契约/依赖）
2. stack():   分层结构（内核：入口→核心→机制）
3. cards():   并列卡片（三个核心抽象）

视觉规格（来自 DESIGN-CONCEPT）：
- viewBox 宽 1000；语义色只用于标题与描边，正文用 --ink-2
- 节点 rx=8、描边 1.5；标题 17px 粗体、要点 14px；文字纵向均匀分布、不挤顶
- 箭头统一；无装饰性文字；无证据编号（图注里给）
"""
import argparse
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
    """cols: [(标题, 色, [要点...])] — 三栏等宽"""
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
    """layers: [(左标签, 左色, 中间块标题, 中间块说明, 右标签, 右色)]"""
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
    """items: [(标题, 色, [要点...])] — 并列卡片，和 columns 类似但更强调要点分组"""
    return columns(title, items, caption)



def kernel(title, caption):
    """内核专用：上排三形态 → 中排四机制 → 下排缓存/回退"""
    top = ('<rect x="24" y="56" width="280" height="52" rx="8" fill="#f0fdfa" stroke="#0f766e" stroke-width="1.5"/>'
           '<text x="38" y="78" font-size="15" font-weight="700" fill="#0f766e">API Server · :<port></text>'
           '<text x="38" y="98" font-size="14" fill="#334155">entry.api → entryMethod</text>'
           '<rect x="360" y="56" width="280" height="52" rx="8" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/>'
           '<text x="374" y="78" font-size="15" font-weight="700" fill="#2563eb">ServerCore · Koa</text>'
           '<text x="374" y="98" font-size="14" fill="#334155">中间件 · processor 可替换</text>'
           '<rect x="696" y="56" width="280" height="52" rx="8" fill="#fffbeb" stroke="#b45309" stroke-width="1.5"/>'
           '<text x="710" y="78" font-size="15" font-weight="700" fill="#b45309">Render Server · :<port></text>'
           '<text x="710" y="98" font-size="14" fill="#334155">entry.node → renderer</text>'
           '<line x1="304" y1="82" x2="360" y2="82" stroke="#64748b" stroke-width="1.5"/>'
           '<line x1="640" y1="82" x2="696" y2="82" stroke="#64748b" stroke-width="1.5"/>')
    mechs = [('标识注册中心','blue',['路由 + 工件 + 扩展注册','三类缓存 / 动态路由']),
             ('请求链','violet',['入口项 → sweepers','中间件分派']),
             ('模块与资源','amber',['shared 正反依赖 decache','资源三级回退 + GC']),
             ('worker','violet',['标识 驱动单例守护','15s 退避重启']),
             ('可观测','red',['log timeline / APM','health 425→500'])]
    mid = '<text x="24" y="140" font-size="14" font-weight="700" fill="#64748b">五个核心机制</text>'
    for i,(name,color,pts) in enumerate(mechs):
        x=24+i*192
        mid += f'<rect x="{x}" y="152" width="182" height="90" rx="8" fill="{WASH[color]}" stroke="{C[color]}" stroke-width="1.5"/>'
        mid += f'<text x="{x+14}" y="178" font-size="15" font-weight="700" fill="{C[color]}">{name}</text>'
        for j,pt in enumerate(pts):
            mid += f'<text x="{x+14}" y="{202+j*22}" font-size="14" fill="{INK2}">{pt}</text>'
    low = '<text x="24" y="278" font-size="14" font-weight="700" fill="#64748b">标识三类缓存与资源回退</text>'
    triples = [('http · URL+tag','blue'),('dynamic-http · 路由+host/tag','violet'),('extension · 标识 精确','amber'),
               ('本地临时文件','teal'),('共享缓存 HTTP','blue'),('对象存储 OSS','amber')]
    for i,(label,color) in enumerate(triples):
        x=24+(i%3)*323; y=292+(i//3)*44
        low += f'<rect x="{x}" y="{y}" width="310" height="36" rx="6" fill="{WASH[color]}" stroke="{C[color]}" stroke-width="1.2"/>'
        low += f'<text x="{x+12}" y="{y+23}" font-size="14" fill="{INK2}">{label}</text>'
    return wrap(title, top+mid+low, 400, caption)

ARCHS = {
    # (文件, 图索引, 类型, 参数)
    "c0.html": [
        (0, "columns", "示例体系三块拼图", [
            ("工作台 · 开发者侧", "teal", [
                "example-workbench · Electron",
                "7 菜单：建工程 / 内核 / 发布",
                "本地内核托管 + 标识 维护",
                "内置 MCP Server（六类工具）",
            ]),
            ("脚手架 · 工程侧", "amber", [
                "example-projects · npm monorepo",
                "5 类工程：desktop / api / vue3…",
                "build → manifest.json + 标识",
                "产出 @scope/*-core 系列包",
            ]),
            ("内核 · 服务端运行时", "blue", [
                "example-architecture · 若干包",
                "API :<port> / Render :<port>",
                "共享 Koa 内核，renderer 可替换",
                "标识路由 / 中间件 / APM",
            ]),
        ], "图 A1：三块拼图。回答「它是什么、开发者与用户各接触哪一块」。"),
        (1, "stack", "示例体系下钻地图", [
            ("工作台 · Electron", "teal", "启动链 → 7 菜单 → IPC → 本地内核", "建工程 → 标识 维护 → 发布 → MCP", "c12", "teal"),
            ("脚手架 · monorepo", "amber", "ScaffoldCore → 工程类型 → ManifestPlugin", "产出 标识 → ws 注册给工作台", "c13", "amber"),
            ("内核 · Node 服务", "blue", "请求链 · 标识三类缓存 · 模块热更新", "资源三级回退 · worker 守护 · 可观测", "c7", "blue"),
        ], "示例体系下钻地图。回答「哪些块可继续下钻、深钻去哪章」。"),
    ],
    "c7.html": [
        (5, "kernel", "内核：两个服务形态共享一个 Koa 内核", None,
         "图 A5：内核结构总览。回答「内核由哪两个服务形态、哪五个核心机制组成」。(A1)(A2)(A4)(A10)(A11)(A12)(A13)"),
        (6, "columns", "三个核心抽象", [
            ("标识", "violet", [
                "路由表 + 工件清单 + 扩展注册",
                "脚手架生成 → 工作台维护 → 内核消费",
                "三类缓存 / 动态路由 / deepFreeze",
            ]),
            ("global.app", "teal", [
                "冻结 + Proxy 的只读门面",
                "非 DI：set / delete 抛错",
                "暴露 require / configCenter 等",
            ]),
            ("RequestContext", "amber", [
                "面向业务的 ctx 封装",
                "request / response / log / template",
                "RequestBody.parse 缓存在 请求上下文",
            ]),
        ], "三个核心抽象。回答「标识 / global.app / RequestContext 各是什么、谁消费」。"),
    ],
    "c3.html": [
        (0, "columns", "三块职责对照", [
            ("内核 · 服务端运行时", "blue", [
                "负责：请求处理 / 标识 寻址",
                "负责：模块加载 / 资源 / 可观测",
                "产物：HTML 或 API 结果",
                "不负责：工程创建 / 编译 / 发布",
            ]),
            ("工作台 · 开发者本机", "teal", [
                "负责：建工程 / 托管本地内核",
                "负责：维护 标识 / 串发布",
                "产物：工程目录 / 本地服务 / 发布",
                "不负责：业务逻辑 / 编译产物",
            ]),
            ("脚手架 · 工程标准件", "amber", [
                "负责：工程类型 / 编译 / manifest",
                "产物：manifest.json / 资源",
                "不负责：运行时请求 / 发布决策",
                "深钻 → c13",
            ]),
        ], "图 A3：三块职责对照。回答「每块负责什么、不负责什么」。"),
    ],
    "c14.html": [
        (0, "columns", "三块拼图的数据与契约", [
            ("内核", "blue", [
                "数据：标识 格式 + 三类缓存",
                "配置：provider(启动) / center(运行时)",
                "契约：entry.api / node / framework",
                "RequestContext 提供 req/resp/log…",
            ]),
            ("工作台", "teal", [
                "数据：工程库 + 本地 标识 文件",
                "配置：dev/prod + REMOTE_CONFIG",
                "契约：event-center CALL_FUNCTION",
                "回包 eventName_res_id",
            ]),
            ("脚手架", "amber", [
                "数据：manifest.json",
                "配置：config + env/*.json",
                "契约：id-utils getUrn / getModule",
                "bindingType / resourceType",
            ]),
        ], "图 A9：数据与契约对照。回答「每块管什么数据、靠什么契约对接」。"),
    ],
    "c9.html": [
        (0, "columns", "三块拼图的外部依赖", [
            ("内核依赖", "blue", [
                "配置中心 业务配置",
                "注册中心 标识 注册（dev 父进程 IPC）",
                "OSS 资源三级回退",
                "zookeeper / Kafka / 实验服务",
            ]),
            ("工作台依赖", "teal", [
                "REMOTE_CONFIG 轮询",
                "Jenkins 日志判发布成败",
                "Gated GraphQL onlineState 灰度",
                "本地 render/api 子进程",
            ]),
            ("脚手架依赖", "amber", [
                "NPM 私仓（主从备份）",
                "对象存储 / CDN",
                "dev-server ws:8200",
                "webpack / env-config-checker",
            ]),
        ], "图 A10：依赖对照。回答「每块依赖谁、有没有共同依赖」。"),
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    base = Path(ap.parse_args().base)
    for fname, specs in ARCHS.items():
        p = base / "sections" / fname
        s = p.read_text(encoding="utf-8")
        figs = list(re.finditer(r'<figure>.*?</figure>', s, re.S))
        # 从后往前替换，避免位置漂移
        for idx, kind, title, arg, cap in sorted(specs, key=lambda x: -x[0]):
            # 优先按 caption 关键词定位，索引只作兜底
            key = re.search(r'图 A\d+：(.+?)。', cap)
            key = key.group(1)[:8] if key else title[:8]
            m = next((f for f in figs if key in f.group(0)), None)
            if m is None and idx < len(figs):
                m = figs[idx]
            if m is None:
                print(f"  跳过 {fname} {title}：找不到")
                continue
            if kind == "columns":
                new = columns(title, arg, cap)
            elif kind == "stack":
                new = stack(title, arg, cap)
            elif kind == "kernel":
                new = kernel(title, cap)
            else:
                new = cards(title, arg, cap)
            s = s[:m.start()] + new + s[m.end():]
        p.write_text(s, encoding="utf-8")
    print(f"重绘架构图：{sum(len(v) for v in ARCHS.values())} 张")


if __name__ == "__main__":
    main()
