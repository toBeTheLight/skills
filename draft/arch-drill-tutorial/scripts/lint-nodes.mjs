#!/usr/bin/env node
/**
 * 必答项校验：节点三问、尺度层级、停止点、证据、路径连通性。
 *
 * 用法: node scripts/lint-nodes.mjs <教程目录>
 * 退出码: 0 通过 / 1 有 error / 2 用法错
 *
 * 判据来自 references/方法/节点必答项.md。
 */
import fs from 'node:fs'
import path from 'node:path'

const SCALES = ['系统', '模块', '单元', '机制']
const VIEWS = ['structure', 'sequence', 'decision']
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

const N = data.nodes || {}
const ids = Object.keys(N)
const gaps = new Set(data.gaps || [])
if (!data.root || !N[data.root]) err('root 缺失或指向不存在的节点')
if (N[data.root] && N[data.root].scale !== '系统') err(`根节点尺度必须是「系统」，实际「${N[data.root].scale}」`)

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

for (const [id, n] of Object.entries(N)) {
  for (const k of ['title', 'scale', 'view', 'oneLine', 'boundary', 'contract', 'decisions', 'stop']) {
    if (n[k] === undefined || n[k] === null || n[k] === '') err(`${id}: 缺少 ${k}`)
  }
  if (n.title && n.title.length > 20) err(`${id}: title 超过 20 字（${n.title.length}）`)
  if (n.scale && !SCALES.includes(n.scale)) err(`${id}: scale 非法「${n.scale}」`)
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
  if (kids.length > 9) err(`${id}: 同层 ${kids.length} 个子节点，超过 9，应合并`)
  for (const c of kids) {
    if (!N[c]) { err(`${id}: children 指向不存在的节点 ${c}`); continue }
    if (SCALES.indexOf(N[c].scale) <= SCALES.indexOf(n.scale)) {
      err(`${id}(${n.scale}) 的子节点 ${c} 尺度是「${N[c].scale}」，必须更低一级`)
    }
  }
  if (depth(id) > 4) err(`${id}: 深度 ${depth(id)} 超过 4 层`)
}

const titles = new Map()
for (const [id, n] of Object.entries(N)) {
  if (!n.title) continue
  if (titles.has(n.title)) warn(`title 重复：${titles.get(n.title)} 与 ${id} 都叫「${n.title}」`)
  titles.set(n.title, id)
}

const paths = data.paths || []
if (paths.length < 3) err(`路径只有 ${paths.length} 条，至少 3 条（加一处 / 排一障 / 改一规则）`)
for (const p of paths) {
  const label = p.id || p.name || '(未命名)'
  if (!p.name) err(`${label}: 缺少 name`)
  if (!p.note) err(`${label}: 缺少 note（这条路径回答什么）`)
  const st = p.nodes || []
  if (st.length < 3) err(`${label}: 只有 ${st.length} 站，跨层路径至少 3 站`)
  if (st.length > 7) err(`${label}: ${st.length} 站，超过 7 站应拆分`)
  for (const id of st) if (!N[id]) err(`${label}: 站点 ${id} 不存在`)
}

console.log(`lint-nodes: ${dir}`)
console.log(`节点 ${Object.keys(N).length} 个 / 路径 ${paths.length} 条 / 登记缺口 ${gaps.size} 个`)
for (const m of errors) console.log(`[ERROR] ${m}`)
for (const m of warns) console.log(`[WARN]  ${m}`)
console.log(`\n${errors.length} error(s), ${warns.length} warning(s)`)
process.exit(errors.length ? 1 : 0)
