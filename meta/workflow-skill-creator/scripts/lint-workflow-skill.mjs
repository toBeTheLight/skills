#!/usr/bin/env node
/**
 * Workflow Skill 校验器
 * 用法: node scripts/lint-workflow-skill.mjs <skill-dir>
 *
 * 检查四层：
 * 1. 结构与预算：front matter、主文件核心章节与行数、SOP 骨架与子文档边界、体积预算、白名单
 * 2. 图：workflow.json 的节点、边、phases、并行、汇合、补偿、幂等
 * 3. 一致性：workflow.json ↔ SKILL.md ↔ 工作流 sop（含写集） ↔ .publishfiles
 * 4. 引用完整性：孤儿文档、Markdown 断链、运行文档反链 dev/ 检查
 */
import fs from 'node:fs'
import path from 'node:path'

const target = process.argv[2]
if (!target) {
  console.error('用法: node scripts/lint-workflow-skill.mjs <skill-dir>')
  process.exit(2)
}

const root = path.resolve(target)
const errors = []
const warns = []
const infos = []
const err = (m) => errors.push(m)
const warn = (m) => warns.push(m)
const info = (m) => infos.push(m)
const exists = (p) => fs.existsSync(p)
const rel = (p) => path.relative(root, p).split(path.sep).join('/')

function readSkillFile () {
  for (const n of ['SKILL.md', 'skill.md']) {
    const p = path.join(root, n)
    if (exists(p)) return p
  }
  return null
}

function walk (dir) {
  if (!exists(dir)) return []
  const out = []
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.name === 'node_modules' || e.name === 'dev' || e.name === 'examples' || e.name.startsWith('.')) continue
    const full = path.join(dir, e.name)
    if (e.isDirectory()) out.push(...walk(full))
    else out.push(full)
  }
  return out
}

/** 去除 Markdown 围栏代码块内容，避免示例代码中的虚构路径触发断链或反链误报 */
function stripFencedCode (mdText) {
  return mdText.replace(/^```[\s\S]*?^```/gm, '')
}

function hasPlaceholder (p) {
  return /[<>{}*]/.test(p) || p.startsWith('vendor/')
}

function checkDocLinks (relPath, rawText) {
  const prose = stripFencedCode(rawText)
  const fileDir = path.dirname(path.join(root, relPath))

  // 1) 反引号中的显式路径（相对 skill 根）
  const codePathRe = /`((?:工作流|references|scripts|templates|tools)\/[^`\s)]+\.(?:md|json|mjs|cjs|js|vue|sh))`/g
  for (const m of prose.matchAll(codePathRe)) {
    const ref = m[1]
    if (hasPlaceholder(ref)) continue
    if (!exists(path.join(root, ref))) {
      err(`${relPath}: 断链引用 ${ref}`)
    }
  }

  // 2) Markdown 链接 [text](target)
  const mdLinkRe = /\]\(([^)#\s]+(?:\.(?:md|json|mjs|cjs|js|vue|sh)))\)/g
  for (const m of prose.matchAll(mdLinkRe)) {
    const ref = m[1]
    if (/^(?:https?:|mailto:|#)/.test(ref) || hasPlaceholder(ref)) continue
    if (ref.startsWith('dev/') || /(?:^|\/)dev\//.test(ref)) {
      err(`${relPath}: 运行文档不得引用 dev/ 下文件（${ref}）`)
      continue
    }
    const resolved = path.resolve(fileDir, ref)
    if (!exists(resolved)) {
      err(`${relPath}: Markdown 断链 (${ref})`)
    }
  }

  // 3) 运行文档反引号引用 dev/ 具体文件（允许泛指目录 `dev/` 说明设计材料去向）
  const devFileRe = /`(dev\/[^`\s)]+\.[a-z0-9]+)`/gi
  for (const m of prose.matchAll(devFileRe)) {
    if (hasPlaceholder(m[1])) continue
    err(`${relPath}: 运行文档不得引用 dev/ 下具体文件（${m[1]}）`)
  }
}

const skillPath = readSkillFile()
if (!skillPath) {
  console.error(`[ERROR] ${root} 下没有 SKILL.md`)
  process.exit(1)
}
const body = fs.readFileSync(skillPath, 'utf8')
const skillBase = path.basename(skillPath)
const dirName = path.basename(root)
const lines = body.split('\n')

// ---------- 1. front matter、核心章节与规模 ----------
if (lines[0].trim() !== '---') err(`${skillBase}: 缺少 front matter`)
const close = lines.indexOf('---', 1)
if (close < 0) err(`${skillBase}: front matter 未闭合`)
const fm = close > 0 ? lines.slice(1, close) : []
const field = (key) => {
  const line = fm.find((l) => l.startsWith(`${key}:`))
  return line ? line.slice(key.length + 1).trim() : ''
}
const fmName = field('name').replace(/^["']|["']$/g, '')
const fmDesc = field('description')
if (!fmName) err(`${skillBase}: 缺少 name`)
if (!fmDesc) err(`${skillBase}: 缺少 description`)
if (fmName && !/^[a-z0-9-]+$/.test(fmName)) err(`${skillBase}: name 必须是 hyphen-case`)
if (fmName && fmName !== dirName) err(`${skillBase}: name(${fmName}) 与目录名(${dirName}) 不一致`)
if (fmDesc.length > 1024) err(`${skillBase}: description 超过 1024 字符`)
if (fmDesc && fmDesc.includes('\n')) err(`${skillBase}: description 必须单行`)
if (lines.length > 500) err(`${skillBase}: ${lines.length} 行，超过 500 行硬上限`)
else if (lines.length > 300) info(`${skillBase}: ${lines.length} 行，建议压到 300 行内`)
if (/TODO|TBD|FIXME/.test(body)) err(`${skillBase}: 存在未完成标记（TODO/TBD/FIXME）`)

const skillHeads = [...body.matchAll(/^##\s+(.+)$/gm)].map((m) => m[1].trim())
for (const reqHead of ['在制品', '作业流程']) {
  if (!skillHeads.some((h) => h.startsWith(reqHead))) {
    err(`${skillBase}: 缺少核心章节「## ${reqHead}」`)
  }
}
if (!skillHeads.some((h) => h.startsWith('异常') || h.startsWith('失败路由'))) {
  err(`${skillBase}: 缺少失败路由章节（## 异常与失败返回 或 ## 失败路由）`)
}
checkDocLinks(skillBase, body)

// ---------- 2. workflow.json ----------
const graphPath = path.join(root, 'workflow.json')
let graph = null
if (!exists(graphPath)) {
  err('缺少 workflow.json（图是唯一事实源）')
} else {
  try {
    graph = JSON.parse(fs.readFileSync(graphPath, 'utf8'))
  } catch (e) {
    err(`workflow.json 解析失败：${e.message}`)
  }
}

const TYPES = ['program', 'stop', 'branch', 'parallel', 'join', 'compensate', 'gate']
const ART_TYPES = ['string', 'number', 'boolean', 'object', 'array', 'enum']
const ROLES = ['idempotency', 'version', 'evidence']
const MERGES = ['all', 'any', 'partial']
let nodeMap = new Map()
let nodes = []

if (graph) {
  if (graph.name !== dirName) err(`workflow.json name(${graph.name}) 与目录名(${dirName}) 不一致`)
  if (fmName && graph.name !== fmName) err(`workflow.json name(${graph.name}) 与 SKILL.md name(${fmName}) 不一致`)
  if (!['L1', 'L2', 'L3'].includes(graph.level)) err(`workflow.json level 必须是 L1/L2/L3，实际 ${graph.level}`)
  if (!graph.version) err('workflow.json 缺少 version')
  if (!graph.entry) err('workflow.json 缺少 entry')
  nodes = Array.isArray(graph.nodes) ? graph.nodes : []
  if (!nodes.length) err('workflow.json 没有 nodes')

  const ids = new Set()
  for (const n of nodes) {
    if (!n.id) { err('存在没有 id 的节点'); continue }
    if (ids.has(n.id)) err(`节点 id 重复：${n.id}`)
    ids.add(n.id)
    if (!n.type || !TYPES.includes(n.type)) err(`节点 ${n.id} 的 type 非法：${n.type}`)
    if (!n.title) warn(`节点 ${n.id} 缺少 title`)
  }
  nodeMap = new Map(nodes.filter((n) => n.id).map((n) => [n.id, n]))
  if (!nodeMap.has(graph.entry)) err(`entry 指向不存在的节点：${graph.entry}`)

  // 可选 phases 宏观阶段分组校验
  if (graph.phases !== undefined) {
    if (!Array.isArray(graph.phases) || graph.phases.length === 0) {
      err('workflow.json phases 必须是非空数组')
    } else {
      const covered = new Set()
      for (const ph of graph.phases) {
        if (!ph || typeof ph !== 'object' || !ph.id || !ph.title || !Array.isArray(ph.nodes) || !ph.nodes.length) {
          err('workflow.json phases 每项必须包含 id、title 与非空 nodes 数组')
          continue
        }
        for (const nid of ph.nodes) {
          if (!nodeMap.has(nid)) err(`phase ${ph.id} 引用了不存在的节点：${nid}`)
          else if (covered.has(nid)) err(`节点 ${nid} 在多个 phase 中重复归组`)
          else covered.add(nid)
        }
      }
      for (const n of nodes) {
        if (n.id && n.type !== 'compensate' && !covered.has(n.id)) {
          err(`主链节点 ${n.id} 未被任何 phase 覆盖`)
        }
      }
    }
  }

  const artifacts = graph.artifacts && typeof graph.artifacts === 'object' ? graph.artifacts : {}
  if (!Object.keys(artifacts).length) err('workflow.json 没有 artifacts（在制品契约）')

  for (const [f, a] of Object.entries(artifacts)) {
    if (!a || typeof a !== 'object') { err(`字段 ${f} 的定义非法`); continue }
    if (!ART_TYPES.includes(a.type)) err(`字段 ${f} 的 type 非法：${a.type}`)
    if (typeof a.required !== 'boolean') err(`字段 ${f} 缺少 required: true/false`)
    if (a.role && !ROLES.includes(a.role)) err(`字段 ${f} 的 role 非法：${a.role}`)
    const writer = nodeMap.get(a.writer)
    if (!writer) { err(`字段 ${f} 的 writer 不存在：${a.writer}`); continue }
    if (!Array.isArray(writer.writes) || !writer.writes.includes(f)) {
      err(`字段 ${f} 的 writer ${a.writer} 的 writes 里没有它`)
    }
    for (const r of a.readers || []) {
      const rn = nodeMap.get(r)
      if (!rn) { err(`字段 ${f} 的 reader 不存在：${r}`); continue }
      if (!Array.isArray(rn.reads) || !rn.reads.includes(f)) {
        err(`字段 ${f} 的 reader ${r} 的 reads 里没有它`)
      }
      if (writer && rn && nodes.indexOf(rn) <= nodes.indexOf(writer)) {
        err(`字段 ${f} 被 ${r} 读取，但读取排在写者 ${a.writer} 之前`)
      }
    }
  }

  for (const n of nodes) {
    if (!n.id) continue
    const ws = Array.isArray(n.writes) ? n.writes : []
    const rs = Array.isArray(n.reads) ? n.reads : []
    for (const w of ws) {
      if (!artifacts[w]) err(`节点 ${n.id} 写了未声明字段：${w}`)
      else if (artifacts[w].writer !== n.id) err(`节点 ${n.id} 写了字段 ${w}，但声明写者是 ${artifacts[w].writer}`)
    }
    for (const r of rs) {
      if (!artifacts[r]) err(`节点 ${n.id} 读了未声明字段：${r}`)
      else if (!(artifacts[r].readers || []).includes(n.id)) err(`节点 ${n.id} 读了 ${r}，但不在其 readers 里`)
    }
  }

  // 节点类型专项
  const byType = (t) => nodes.filter((n) => n.type === t)
  if (byType('stop').length > 0) {
    const hasStopSection = skillHeads.some((h) => h.startsWith('停点'))
    const hasStopSubHeads = byType('stop').every((s) => new RegExp(`^###\\s+${s.id}\\b`, 'm').test(body))
    if (!hasStopSection && !hasStopSubHeads) {
      err(`${skillBase}: 存在 stop 节点但缺少「## 停点及话术」或对应停点步骤章节`)
    }
  }

  for (const n of nodes) {
    if (!n.id) continue
    if (n.type === 'program' || n.type === 'compensate') {
      if (!n.call) { err(`节点 ${n.id} 缺少 call`); continue }
      if (!n.call.startsWith('工作流/')) { err(`节点 ${n.id} 的 call 必须指向 工作流/<名>/sop.md`); continue }
      if (!exists(path.join(root, n.call))) err(`节点 ${n.id} 的 call 文件不存在：${n.call}`)
    }
    if (n.type === 'stop') {
      if (!/^STOP-\d+$/.test(n.id)) err(`stop 节点 id 必须是 STOP-<n>：${n.id}`)
      if (!n.requires) err(`stop 节点 ${n.id} 缺少 requires`)
      else if (!artifacts[n.requires]) err(`stop 节点 ${n.id} 的 requires 指向未声明字段：${n.requires}`)
      else if (artifacts[n.requires].writer !== n.id) {
        err(`stop 节点 ${n.id} 的 requires(${n.requires}) 写者不是它自己`)
      }
    }
    if (n.type === 'branch') {
      if (!n.guard) err(`branch 节点 ${n.id} 缺少 guard`)
      if (!nodeMap.has(n.then)) err(`branch 节点 ${n.id} 的 then 不存在：${n.then}`)
      if (!nodeMap.has(n.else)) err(`branch 节点 ${n.id} 的 else 不存在：${n.else}`)
      if (n.guard && !Object.keys(artifacts).some((f) => n.guard.includes(f))) {
        warn(`branch 节点 ${n.id} 的 guard 没有引用任何已声明字段`)
      }
    }
    if (n.type === 'parallel') {
      const kids = Array.isArray(n.children) ? n.children : []
      if (kids.length < 2) err(`并行组 ${n.id} 至少需要两个子节点`)
      for (const c of kids) {
        const cn = nodeMap.get(c)
        if (!cn) { err(`并行组 ${n.id} 的子节点不存在：${c}`); continue }
        if (cn.type !== 'program') err(`并行组 ${n.id} 的子节点必须是 program：${c}`)
      }
      const j = nodeMap.get(n.join)
      if (!j) err(`并行组 ${n.id} 的 join 不存在：${n.join}`)
      else if (j.type !== 'join') err(`并行组 ${n.id} 的 join 类型不是 join`)
      else {
        const iJoin = nodes.indexOf(j)
        const iMax = Math.max(...kids.map((c) => nodes.findIndex((x) => x.id === c)))
        if (iJoin <= iMax) err(`并行组 ${n.id} 的 join 必须排在所有子节点之后`)
      }
      for (let i = 0; i < kids.length; i++) {
        for (let k = i + 1; k < kids.length; k++) {
          const a = nodeMap.get(kids[i])
          const b = nodeMap.get(kids[k])
          if (!a || !b) continue
          const shared = (a.writes || []).filter((w) => (b.writes || []).includes(w))
          if (shared.length) err(`并行组 ${n.id} 内 ${a.id} 与 ${b.id} 同写字段：${shared.join(', ')}`)
          const depA = (a.reads || []).filter((r) => (b.writes || []).includes(r))
          const depB = (b.reads || []).filter((r) => (a.writes || []).includes(r))
          if (depA.length) err(`并行组 ${n.id} 内 ${a.id} 读取了同组 ${b.id} 的产出：${depA.join(', ')}`)
          if (depB.length) err(`并行组 ${n.id} 内 ${b.id} 读取了同组 ${a.id} 的产出：${depB.join(', ')}`)
        }
      }
      if (n.over && !artifacts[n.over]) err(`并行组 ${n.id} 的 over 指向未声明字段：${n.over}`)
      if (n.over && !Number.isInteger(n.maxConcurrency)) err(`并行组 ${n.id} 扇出时必须写 maxConcurrency`)
    }
    if (n.type === 'join') {
      const m = n.merge || ''
      if (!MERGES.includes(m) && !/^quorum:\d+$/.test(m)) err(`join ${n.id} 的 merge 非法：${m}`)
      if (m === 'partial' || /^quorum:/.test(m)) {
        if (!n.onPartial) err(`join ${n.id} 的 merge 是 ${m}，必须写 onPartial（部分成功口径）`)
        const fi = artifacts.failedItems
        if (!fi) err(`join ${n.id} 部分成功但没有声明 failedItems 字段`)
        else if (fi.writer !== n.id) err(`failedItems 的写者必须是 ${n.id}，实际 ${fi.writer}`)
      }
    }
    if (n.type === 'gate') {
      if (!n.verify) err(`闸门节点 ${n.id} 缺少 verify（验证命令）`)
      if (!(Array.isArray(n.writes) && n.writes.length)) err(`闸门节点 ${n.id} 必须写结论字段`)
    }
    if (n.condition !== undefined && typeof n.condition !== 'string') {
      err(`节点 ${n.id} 的 condition 必须是字符串`)
    }
    if (n.type === 'compensate') {
      const t = nodeMap.get(n.for)
      if (!t) err(`补偿节点 ${n.id} 的 for 不存在：${n.for}`)
      else {
        if (t.type !== 'program') err(`补偿节点 ${n.id} 的目标不是 program：${n.for}`)
        if (t.irreversible !== true) err(`补偿节点 ${n.id} 的目标 ${n.for} 没有标 irreversible`)
      }
      if (!(Array.isArray(n.writes) && n.writes.length)) err(`补偿节点 ${n.id} 必须写自己的结果字段`)
    }
  }

  // 不可逆、外部写
  const stopIdx = nodes.map((n, i) => (n.type === 'stop' ? i : -1)).filter((i) => i >= 0)
  for (const n of byType('program')) {
    if (n.irreversible === true) {
      const idx = nodes.indexOf(n)
      if (!stopIdx.some((i) => i < idx)) err(`不可逆节点 ${n.id} 之前没有停点`)
      const comp = nodes.find((c) => c.type === 'compensate' && c.for === n.id)
      if (!comp && !n.noCompensation) err(`不可逆节点 ${n.id} 既没有补偿节点，也没有 noCompensation 理由`)
    }
    if (n.externalWrite === true) {
      const idem = Object.entries(artifacts).find(([, a]) => a.role === 'idempotency' && (a.readers || []).includes(n.id))
      if (!idem && !n.idempotency) err(`外部写节点 ${n.id} 没有幂等键来源（role: idempotency 字段或 idempotency 说明）`)
    }
  }

  // 级别与结构能力
  const hasP = byType('parallel').length > 0
  const hasJ = byType('join').length > 0
  const hasB = byType('branch').length > 0
  const hasC = byType('compensate').length > 0
  if (graph.level === 'L1') {
    if (byType('program').length !== 1) err(`L1 只能有 1 个 program 节点，实际 ${byType('program').length}`)
    if (byType('stop').length > 1) err('L1 最多 1 个停点')
    if (hasP || hasJ || hasB || hasC) err('L1 不允许并行 / 汇合 / 分支 / 补偿')
  }
  if (graph.level === 'L2') {
    if (!byType('program').length) err('L2 至少需要 1 个 program 节点')
    if (hasP || hasJ) err('L2 不允许并行 / 汇合；需要请升 L3')
    if (hasB) err('L2 不允许分支节点；需要请升 L3')
    if (hasC) err('L2 不允许补偿；需要请升 L3')
  }
  if (graph.level === 'L3') {
    if (!hasP && !hasB && !hasC) err('L3 至少需要一个 parallel / branch / compensate 节点')
  }

  // 工作流文件与图互查
  const calls = new Set(nodes.filter((n) => n.call).map((n) => n.call))
  const sopFiles = walk(path.join(root, '工作流')).filter((f) => /\.md$/.test(f)).map(rel)
  for (const f of sopFiles) {
    if (!/^工作流\/[^/]+\/sop\.md$/.test(f)) continue
    if (!calls.has(f)) err(`${f}: 没有被 workflow.json 的任何节点引用`)
  }

  // 一致性：主文件必须出现每个节点、每个 call、每个字段
  const levelMatch = body.match(/级别[：:]\s*(L[123])/)
  if (!levelMatch) err(`${skillBase}: 缺少「级别：L1/L2/L3」声明`)
  else if (levelMatch[1] !== graph.level) err(`${skillBase}: 级别声明 ${levelMatch[1]} 与 workflow.json 的 ${graph.level} 不一致`)
  for (const n of nodes) {
    if (n.id && !body.includes(n.id)) err(`${skillBase}: 没有提到节点 ${n.id}`)
  }
  for (const c of calls) {
    if (!body.includes(c)) err(`${skillBase}: 没有提到工作流 ${c}`)
  }
  for (const f of Object.keys(artifacts)) {
    if (!body.includes(f)) err(`${skillBase}: 在制品表缺少字段 ${f}`)
  }
}

// ---------- 3. 工作流 sop 骨架、节点内子文档、references 与体积预算 ----------
const SECTIONS = ['适用', '输入', '产出', '不适用', '前提', '判据', '在制品', '作业流程', '异常', '输出与痕迹', '验收', '资源索引']
const STEP_FIELDS = ['输入', '动作', '产出', '判定', '下一步']
const docRoots = ['工作流', 'references'].filter((d) => exists(path.join(root, d)))
const refFiles = docRoots.flatMap((d) => walk(path.join(root, d))).filter((f) => f.endsWith('.md'))
const workflowTexts = new Map()

for (const f of refFiles) {
  const relPath = rel(f)
  const text = fs.readFileSync(f, 'utf8')
  const docLines = text.split('\n')
  const isWorkflowDoc = relPath.startsWith('工作流/')
  const isMainSop = /^工作流\/[^/]+\/sop\.md$/.test(relPath)
  const isWorkflowSubDoc = isWorkflowDoc && !isMainSop

  if (isWorkflowDoc) workflowTexts.set(relPath, text)
  checkDocLinks(relPath, text)

  if (isMainSop) {
    const heads = [...text.matchAll(/^##\s+(.+)$/gm)].map((m) => m[1].trim())
    const missing = SECTIONS.filter((s) => !heads.some((h) => h.startsWith(s)))
    if (missing.length) err(`${relPath}: 缺少章节 ${missing.join(' / ')}`)
    if (docLines.length > 140) {
      warn(`${relPath}: ${docLines.length} 行（>140），建议拆分为轻量路由 sop.md + 同目录互斥/轻重子文档`)
    }
    for (const chunk of text.split(/^###\s+(?=\d)/m).slice(1)) {
      const title = chunk.split('\n')[0].trim()
      const lack = STEP_FIELDS.filter((k) => !chunk.includes(k))
      if (lack.length) warn(`${relPath}: 步骤「${title}」缺少字段：${lack.join(' / ')}`)
    }

    // 核对 SOP「在制品」写行与 workflow.json 对应节点 writes 双向一致性（仅在写行声明了反引号字段名时启用）
    const ownNode = nodes.find((n) => n.call === relPath)
    if (ownNode && Array.isArray(ownNode.writes) && ownNode.writes.length > 0) {
      const artMatch = text.match(/^##\s+在制品[\s\S]*?(?=^##\s+|\Z)/m)
      if (artMatch) {
        const writeLine = artMatch[0].match(/^\s*[-*]\s*写[：:].+$/m)
        if (writeLine) {
          const declaredInSop = [...writeLine[0].matchAll(/`([a-zA-Z_][a-zA-Z0-9_]*)`/g)].map((m) => m[1])
          if (declaredInSop.length > 0) {
            for (const w of ownNode.writes) {
              if (!declaredInSop.includes(w)) {
                err(`${relPath}: 「在制品」写集缺少 workflow.json 声明字段 ${w}`)
              }
            }
            for (const d of declaredInSop) {
              if (!ownNode.writes.includes(d)) {
                err(`${relPath}: 「在制品」写集声明了 workflow.json 未归属本节点的字段 ${d}`)
              }
            }
          }
        }
      }
    }
  }

  // 主 SOP 与同工作流目录内子文档均须遵守：禁 STOP 编号、禁跨工作流引用
  if (isMainSop || isWorkflowSubDoc) {
    const prose = stripFencedCode(text)
    if (/STOP-\d/.test(prose)) err(`${relPath}: 工作流不得引用主文件停点编号`)
    const ownDir = relPath.split('/')[1]
    const ownNode = nodes.find((n) => n.call === `工作流/${ownDir}/sop.md`)
    const ownId = ownNode?.id
    if (isMainSop) {
      const foreign = [...new Set([...prose.matchAll(/\bS\d+\b/g)].map((m) => m[0]))].filter((id) => id !== ownId)
      if (foreign.length) warn(`${relPath}: 引用了主流程其他节点编号 ${foreign.join(', ')}`)
    }
    for (const m of prose.matchAll(/工作流\/([^/\s`]+)\//g)) {
      if (m[1].startsWith('<')) continue
      if (m[1] !== ownDir) err(`${relPath}: 工作流不得引用其他工作流（${m[0]}）`)
    }
  }

  if (relPath.startsWith('references/')) {
    if (/^##\s+作业流程/m.test(text)) err(`${relPath}: references 不得包含 ## 作业流程`)
    if (/\]\([^)]*工作流\//.test(text) || /见\s*`?工作流\//.test(text)) {
      err(`${relPath}: references 不得把工作流当依赖引用`)
    }
    if (docLines.length > 250) {
      const top = docLines.slice(0, 40).join('\n')
      if (!/(跳查|速查|目录|导览|索引)/.test(top)) {
        warn(`${relPath}: ${docLines.length} 行（>250）且顶部缺少按需跳查导览`)
      }
    }
  }
  if (/\]\([^)]*SKILL\.md[^)]*\)/.test(text)) err(`${relPath}: 文档不得反向链接 SKILL.md`)
}

// ---------- 4. 孤儿与引用 ----------
const linkRe = /(?:工作流|references|scripts|templates|tools)\/[^\s`'"）)]+\.(?:json|mjs|cjs|js|md|vue)/g
const mentions = new Set()
for (const m of body.matchAll(linkRe)) mentions.add(m[0].replace(/[.。,；;]+$/, ''))
const allWorkflowText = [...workflowTexts.values()].join('\n')

for (const f of refFiles) {
  const relPath = rel(f)
  let referenced = mentions.has(relPath) || allWorkflowText.includes(relPath)
  if (/^工作流\/[^/]+\/sop\.md$/.test(relPath)) {
    referenced = body.includes(relPath)
  } else if (relPath.startsWith('工作流/')) {
    // 同工作流目录下的子文档可由本目录 sop.md（相对链接或全路径）或 SKILL.md 引用
    const ownDir = relPath.split('/')[1]
    const baseName = path.basename(relPath)
    const ownSopText = workflowTexts.get(`工作流/${ownDir}/sop.md`) || ''
    referenced =
      body.includes(relPath) ||
      ownSopText.includes(relPath) ||
      ownSopText.includes(`./${baseName}`) ||
      ownSopText.includes(`(${baseName})`)
  }
  if (!referenced) err(`${relPath}: 孤儿文档（未被 ${skillBase} 或所属工作流引用）`)
}

for (const f of walk(root)) {
  const relPath = rel(f)
  if (relPath.startsWith('工作流/') || relPath.startsWith('references/')) continue
  if (!/\/(scripts|templates)\//.test(`/${relPath}`)) continue
  if (!mentions.has(relPath) && !allWorkflowText.includes(relPath)) {
    warn(`${relPath}: 未被 ${skillBase} 或工作流引用（孤儿候选）`)
  }
}

// ---------- 5. 发布白名单 ----------
const pf = path.join(root, '.publishfiles')
if (!exists(pf)) {
  err('缺少 .publishfiles')
} else {
  const entries = fs.readFileSync(pf, 'utf8')
    .split(/\r?\n/)
    .map((l) => l.replace(/#.*$/, '').trim())
    .filter(Boolean)
  for (const e of entries) {
    if (e.startsWith('dev')) err(`.publishfiles 不得包含 dev：${e}`)
    if (!exists(path.join(root, e))) err(`.publishfiles 路径不存在：${e}`)
  }
  for (const must of ['SKILL.md', 'workflow.json']) {
    if (!entries.includes(must)) err(`.publishfiles 必须包含 ${must}`)
  }
}

// ---------- 输出 ----------
console.log(`lint: ${root}`)
console.log(`skill: ${skillBase} (${lines.length} 行)`)
if (graph) console.log(`graph: ${graph.level || '?'} / ${nodes.length} 节点 / ${Object.keys(graph.artifacts || {}).length} 字段`)
for (const m of errors) console.log(`[ERROR] ${m}`)
for (const m of warns) console.log(`[WARN]  ${m}`)
for (const m of infos) console.log(`[INFO]  ${m}`)
console.log(`\n${errors.length} error(s), ${warns.length} warning(s)`)
process.exit(errors.length ? 1 : 0)
