#!/usr/bin/env node
/**
 * Workflow Skill 校验器
 * 用法: node scripts/lint-workflow-skill.mjs <skill-dir>
 *
 * 检查三层：
 * 1. 结构：front matter、行数、骨架、孤儿与反向引用、白名单
 * 2. 图：workflow.json 的节点、边、并行、汇合、补偿、幂等
 * 3. 一致性：workflow.json ↔ SKILL.md ↔ 工作流 sop ↔ .publishfiles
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

const skillPath = readSkillFile()
if (!skillPath) {
  console.error(`[ERROR] ${root} 下没有 SKILL.md`)
  process.exit(1)
}
const body = fs.readFileSync(skillPath, 'utf8')
const skillBase = path.basename(skillPath)
const dirName = path.basename(root)
const lines = body.split('\n')

// ---------- 1. front matter 与规模 ----------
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
      // 写集两两不相交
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

// ---------- 3. 工作流 sop 骨架 ----------
const SECTIONS = ['适用', '输入', '产出', '不适用', '前提', '判据', '在制品', '作业流程', '异常', '输出与痕迹', '验收', '资源索引']
const STEP_FIELDS = ['输入', '动作', '产出', '判定', '下一步']
const docRoots = ['工作流', 'references'].filter((d) => exists(path.join(root, d)))
const refFiles = docRoots.flatMap((d) => walk(path.join(root, d))).filter((f) => f.endsWith('.md'))
const sopTexts = new Map()

for (const f of refFiles) {
  const relPath = rel(f)
  const text = fs.readFileSync(f, 'utf8')
  const isSop = /^工作流\/[^/]+\/sop\.md$/.test(relPath)
  if (isSop) sopTexts.set(relPath, text)

  if (isSop) {
    const heads = [...text.matchAll(/^##\s+(.+)$/gm)].map((m) => m[1].trim())
    const missing = SECTIONS.filter((s) => !heads.some((h) => h.startsWith(s)))
    if (missing.length) err(`${relPath}: 缺少章节 ${missing.join(' / ')}`)
    for (const chunk of text.split(/^###\s+(?=\d)/m).slice(1)) {
      const title = chunk.split('\n')[0].trim()
      const lack = STEP_FIELDS.filter((k) => !chunk.includes(k))
      if (lack.length) warn(`${relPath}: 步骤「${title}」缺少字段：${lack.join(' / ')}`)
    }
    if (/STOP-\d/.test(text)) err(`${relPath}: 工作流不得引用主文件停点编号`)
    // 账本 id 与节点 id 同名：允许引用「本节点自己」的 id，引用别人的才告警
    const ownId = nodes.find((n) => n.call === relPath)?.id
    const foreign = [...new Set([...text.matchAll(/\bS\d+\b/g)].map((m) => m[0]))].filter((id) => id !== ownId)
    if (foreign.length) warn(`${relPath}: 引用了主流程其他节点编号 ${foreign.join(', ')}`)
    const own = relPath.split('/')[1]
    for (const m of text.matchAll(/工作流\/([^/\s`]+)\//g)) {
      if (m[1].startsWith('<')) continue
      if (m[1] !== own) err(`${relPath}: 工作流不得引用其他工作流（${m[0]}）`)
    }
  }

  if (relPath.startsWith('references/')) {
    if (/^##\s+作业流程/m.test(text)) err(`${relPath}: references 不得包含 ## 作业流程`)
    if (/\]\([^)]*工作流\//.test(text) || /见\s*`?工作流\//.test(text)) {
      err(`${relPath}: references 不得把工作流当依赖引用`)
    }
  }
  if (/\]\([^)]*SKILL\.md[^)]*\)/.test(text)) err(`${relPath}: 文档不得反向链接 SKILL.md`)
}

// ---------- 4. 孤儿与引用 ----------
const linkRe = /(?:工作流|references|scripts|templates|tools)\/[^\s`'"）)]+\.(?:json|mjs|cjs|js|md|vue)/g
const mentions = new Set()
for (const m of body.matchAll(linkRe)) mentions.add(m[0].replace(/[.。,；;]+$/, ''))
const workflowText = [...sopTexts.values()].join('\n')

for (const f of refFiles) {
  const relPath = rel(f)
  let referenced = mentions.has(relPath) || workflowText.includes(relPath)
  if (relPath.startsWith('工作流/') && /sop\.md$/.test(relPath)) referenced = body.includes(relPath)
  if (!referenced) err(`${relPath}: 孤儿文档（未被 ${skillBase} 或任何工作流引用）`)
}

for (const f of walk(root)) {
  const relPath = rel(f)
  if (relPath.startsWith('工作流/') || relPath.startsWith('references/')) continue
  if (!/\/(scripts|templates)\//.test(`/${relPath}`)) continue
  if (!mentions.has(relPath)) warn(`${relPath}: 未被 ${skillBase} 引用（孤儿候选）`)
}

// ---------- 5. 发布白名单 ----------
const pf = path.join(root, '.publishfiles')
if (!exists(pf)) {
  err('缺少 .publishfiles')
} else {
  const entries = fs.readFileSync(pf, 'utf8').split(/\r?\n/).map((l) => l.trim()).filter(Boolean)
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
