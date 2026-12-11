#!/usr/bin/env node
/**
 * 必答项校验：动态层级 scales（2–4 级）、静态节点三问、不对称深度、停止点、证据、两组路径（mechanism / task）与逐站解说。
 *
 * 用法: node scripts/lint-nodes.mjs <教程目录>
 * 退出码: 0 通过 / 1 有 error / 2 用法错
 *
 * 判据来自 references/方法/节点必答项.md。
 */
import fs from 'node:fs'
import path from 'node:path'

const DEFAULT_SCALES = ['系统', '模块', '单元', '部件']
const VIEWS = ['structure', 'sequence', 'decision']
const PATH_KINDS = ['mechanism', 'task']
const EMPTY_WHY = /^(解耦|清晰|简单|分层清晰|解耦良好)$/
const EMPTY_COST = /(略微|一定程度|稍微)/
const VAGUE_STOP = /^(了解|知道大概|大概了解|有个印象)/

const target = process.argv[2]
if (!target) {
  console.error('用法: node scripts/lint-nodes.mjs <教程目录>')
  process.exit(2)
}

const dir = path.resolve(target)
const file = path.join(dir, 'nodes.json')
const errors = []
const warns = []
const err = (m) => errors.push(m)
const warn = (m) => warns.push(m)

if (!fs.existsSync(file)) {
  console.error(`缺少 nodes.json: ${file}`)
  process.exit(1)
}

let data
try {
  data = JSON.parse(fs.readFileSync(file, 'utf8'))
} catch (e) {
  console.error(`nodes.json 解析失败: ${e.message}`)
  process.exit(1)
}

let SCALES = DEFAULT_SCALES
if (data.scales !== undefined) {
  if (!Array.isArray(data.scales) || data.scales.length < 2 || data.scales.length > 4) {
    err('scales 必须是长度为 2–4 的字符串数组')
  } else if (new Set(data.scales).size !== data.scales.length) {
    err('scales 中存在重复的层级名称')
  } else if (data.scales.some((s) => typeof s !== 'string' || !s.trim())) {
    err('scales 中存在空层级名称')
  } else {
    SCALES = data.scales
  }
}

const N = data.nodes || {}
const gaps = new Set(data.gaps || [])
if (!data.root || !N[data.root]) err('root 缺失或指向不存在的节点')
if (N[data.root]) {
  if (N[data.root].scale !== SCALES[0]) {
    err(`根节点尺度必须是「${SCALES[0]}」，实际「${N[data.root].scale}」`)
  }
  const rootKids = N[data.root].children || []
  if (rootKids.length < 2) {
    err(`根节点只有 ${rootKids.length} 个子节点，至少需要 2 个独立模块才适合建下钻树`)
  }
}

const parent = {}
for (const [id, n] of Object.entries(N)) {
  for (const c of n.children || []) {
    if (parent[c]) err(`节点 ${c} 有两个父节点：${parent[c]}、${id}`)
    parent[c] = id
  }
}

function depth(id) {
  let d = 1
  let x = id
  const seen = new Set()
  while (parent[x]) {
    if (seen.has(x)) { err(`节点 ${x} 形成环`); break }
    seen.add(x)
    x = parent[x]
    d += 1
  }
  return d
}

let maxDepth = 0
for (const [id, n] of Object.entries(N)) {
  for (const k of ['title', 'scale', 'view', 'oneLine', 'boundary', 'contract', 'decisions', 'stop']) {
    if (n[k] === undefined || n[k] === null || n[k] === '') err(`${id}: 缺少 ${k}`)
  }
  if (n.title && n.title.length > 20) err(`${id}: title 超过 20 字（${n.title.length}）`)
  if (n.scale && !SCALES.includes(n.scale)) err(`${id}: scale「${n.scale}」不在 scales(${SCALES.join('/')}) 中`)
  if (n.view && !VIEWS.includes(n.view)) err(`${id}: view 非法「${n.view}」`)
  if (n.oneLine && /^负责/.test(n.oneLine)) err(`${id}: oneLine 不要以「负责」开头`)
  if (n.boundary) {
    if (!n.boundary.does) err(`${id}: 缺少 boundary.does`)
    if (!n.boundary.not) err(`${id}: 缺少 boundary.not（不负责什么不能为空）`)
  }
  if (n.contract) {
    if (!(n.contract.in || []).length) err(`${id}: contract.in 为空`)
    if (!(n.contract.out || []).length) err(`${id}: contract.out 为空`)
  }
  if (Array.isArray(n.decisions)) {
    if (!n.decisions.length) err(`${id}: 至少需要一条决策`)
    n.decisions.forEach((d, i) => {
      if (!d.what) err(`${id}: 决策 ${i + 1} 缺少 what`)
      if (!d.why) err(`${id}: 决策 ${i + 1} 缺少 why`)
      else if (EMPTY_WHY.test(d.why.trim())) err(`${id}: 决策 ${i + 1} 的 why 是空话：「${d.why}」`)
      if (!d.cost) err(`${id}: 决策 ${i + 1} 缺少 cost`)
      else if (EMPTY_COST.test(d.cost)) err(`${id}: 决策 ${i + 1} 的 cost 用了模糊词：「${d.cost}」`)
    })
  }
  if (n.stop && VAGUE_STOP.test(n.stop.trim())) err(`${id}: stop 不可判断：「${n.stop}」`)
  if (!(n.evidence || []).length && !gaps.has(id)) {
    warn(`${id}: 没有 evidence，也没有在 gaps 里登记`)
  }
  const kids = n.children || []
  if (kids.length === 1) err(`${id}: 只有 1 个子节点（${kids[0]}），应合并到父节点`)
  if (kids.length > 9) err(`${id}: 同层 ${kids.length} 个子节点，超过 9，应合并`)
  for (const c of kids) {
    if (!N[c]) { err(`${id}: children 指向不存在的节点 ${c}`); continue }
    if (SCALES.indexOf(N[c].scale) <= SCALES.indexOf(n.scale)) {
      err(`${id}(${n.scale}) 的子节点 ${c} 尺度是「${N[c].scale}」，必须比父节点更细一级`)
    }
  }
  const d = depth(id)
  if (d > maxDepth) maxDepth = d
  if (d > SCALES.length) err(`${id}: 深度 ${d} 超过 scales 定义的 ${SCALES.length} 层`)
}

const titles = new Map()
for (const [id, n] of Object.entries(N)) {
  if (!n.title) continue
  if (titles.has(n.title)) warn(`title 重复：${titles.get(n.title)} 与 ${id} 都叫「${n.title}」`)
  titles.set(n.title, id)
}

const minStops = SCALES.length <= 2 ? 2 : 3
const paths = data.paths || []
let mechCount = 0
let taskCount = 0
for (const p of paths) {
  const label = p.id || p.name || '(未命名)'
  if (!p.kind || !PATH_KINDS.includes(p.kind)) {
    err(`${label}: kind 必须是 mechanism 或 task（当前「${p.kind || ''}」）`)
  } else if (p.kind === 'mechanism') {
    mechCount += 1
  } else {
    taskCount += 1
  }
  if (!p.name) err(`${label}: 缺少 name`)
  if (!p.note) {
    err(`${label}: 缺少 note（这条路径回答什么）`)
  } else {
    const arrows = (p.note.match(/→/g) || []).length
    if (arrows >= 3 && p.note.length < 40) {
      err(`${label}: note 像电报式词串（含 ${arrows} 个箭头且不足 40 字），请用自然语言说清场景与判据`)
    }
  }
  const st = p.nodes || []
  if (st.length < minStops) err(`${label}: 只有 ${st.length} 站，跨层路径至少 ${minStops} 站`)
  if (st.length > 7) err(`${label}: ${st.length} 站，超过 7 站应拆分`)
  for (const id of st) if (!N[id]) err(`${label}: 站点 ${id} 不存在`)
  if (!Array.isArray(p.stepNotes) || p.stepNotes.length !== st.length) {
    err(`${label}: 必须提供与 nodes 等长的 stepNotes（期望 ${st.length} 条，实际 ${Array.isArray(p.stepNotes) ? p.stepNotes.length : 0} 条）`)
  } else {
    p.stepNotes.forEach((sn, idx) => {
      if (!sn || typeof sn !== 'string' || sn.trim().length < 12) {
        err(`${label}: 第 ${idx + 1} 站 stepNotes 过短或为空（不少于 12 字）`)
      }
    })
  }
}

if (mechCount < 1) err(`核心机制路径（kind=mechanism）只有 ${mechCount} 条，至少需要 1 条`)
if (taskCount < 3) err(`任务排障路径（kind=task）只有 ${taskCount} 条，至少需要 3 条（加一处 / 排一障 / 改一规则）`)

console.log(`lint-nodes: ${dir}`)
console.log(`层级 [${SCALES.join(' → ')}]（最大深度 ${maxDepth}） / 静态节点 ${Object.keys(N).length} 个 / 核心机制 ${mechCount} 条 / 任务排障 ${taskCount} 条 / 登记缺口 ${gaps.size} 个`)
for (const m of errors) console.log(`[ERROR] ${m}`)
for (const m of warns) console.log(`[WARN]  ${m}`)
console.log(`\n${errors.length} error(s), ${warns.length} warning(s)`)
process.exit(errors.length ? 1 : 0)
