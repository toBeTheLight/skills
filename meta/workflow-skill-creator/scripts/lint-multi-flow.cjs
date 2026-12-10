#!/usr/bin/env node
/**
 * 多流程包校验：一个 skill 里有多条流程（flows.json），每条流程各自一张图。
 * 用法: node scripts/lint-multi-flow.cjs <skill-dir>
 *
 * 与单图校验的区别：
 *   - 单图：workflow.json 一个 entry、一条数组顺序；
 *   - 多流程：flows.json 多条流程，各自有 entry 与节点序列，节点 id 全局唯一（账本用它定位）。
 * 共同点：节点必须有落点、sop 必须有骨架、流程文档必须被主文件引用。
 */
const fs = require('node:fs')
const path = require('node:path')

const target = process.argv[2]
if (!target) { console.error('用法: node scripts/lint-multi-flow.cjs <skill-dir>'); process.exit(2) }
const root = path.resolve(target)
const errs = [], warns = []
const err = (m) => errs.push(m)
const warn = (m) => warns.push(m)
const rel = (p) => path.relative(root, p).split(path.sep).join('/')
const has = (p) => fs.existsSync(p)

const skillPath = has(path.join(root, 'SKILL.md')) ? path.join(root, 'SKILL.md') : null
if (!skillPath) { console.error('缺少 SKILL.md'); process.exit(1) }
const body = fs.readFileSync(skillPath, 'utf8')
const flowsPath = path.join(root, 'flows.json')
const singlePath = path.join(root, 'workflow.json')
let flows = {}
let mode = 'multi'
if (has(flowsPath)) {
  flows = JSON.parse(fs.readFileSync(flowsPath, 'utf8')).flows || {}
} else if (has(singlePath)) {
  // 单张图 = 只有一条流程；形态无关，编排才是本质
  mode = 'single'
  const g = JSON.parse(fs.readFileSync(singlePath, 'utf8'))
  const nodes = (g.nodes || []).map((n) => ({ ...n, doc: n.doc || n.call }))
  flows = { main: { title: g.name, level: g.level, entry: g.entry, stops: nodes.filter((n) => n.type === 'stop').map((n) => n.id), gates: nodes.filter((n) => n.type === 'gate').map((n) => n.id), nodes, doc: 'SKILL.md' } }
} else {
  console.error('缺少编排文件：workflow.json 或 flows.json'); process.exit(1)
}
const names = Object.keys(flows)
if (!names.length) err('flows.json 没有流程')

const TYPES = new Set(['program', 'stop', 'branch', 'parallel', 'join', 'compensate', 'gate'])
const seenIds = new Map()
const nodeDocs = new Set()
const SECTIONS = ['适用', '输入', '产出', '不适用', '前提', '判据', '在制品', '作业流程', '异常', '输出与痕迹', '验收', '资源索引']

for (const [fname, f] of Object.entries(flows)) {
  const nodes = f.nodes || []
  if (!nodes.length) err(`${fname}: 没有节点`)
  if (!['L1', 'L2', 'L3'].includes(f.level)) err(`${fname}: level 非法`)
  if (!nodes.some((n) => n.id === f.entry)) err(`${fname}: entry ${f.entry} 不在节点里`)
  let programs = 0
  for (const n of nodes) {
    if (!TYPES.has(n.type)) err(`${fname}/${n.id}: type 非法 ${n.type}`)
    if (seenIds.has(n.id)) err(`节点 id 全局重复：${n.id}（${seenIds.get(n.id)} / ${fname}）`)
    else seenIds.set(n.id, fname)
    if (n.type === 'program' || n.type === 'compensate') {
      programs++
      if (!n.doc) { err(`${fname}/${n.id}: program 缺少 doc`); continue }
      const file = n.doc.split('#')[0]
      if (!has(path.join(root, file))) err(`${fname}/${n.id}: doc 不存在 ${file}`)
      else nodeDocs.add(file)
    }
    if (n.type === 'stop' && !(f.stops || []).includes(n.id)) err(`${fname}/${n.id}: stop 未登记在 stops`)
    if (n.type === 'gate' && !(f.gates || []).includes(n.id)) err(`${fname}/${n.id}: gate 未登记在 gates`)
  }
  if (!programs) err(`${fname}: 至少需要 1 个 program 节点`)
  if (f.level === 'L1' && programs !== 1) err(`${fname}: L1 只能有 1 个 program`)
  if (f.level === 'L2' && nodes.some((n) => ['parallel', 'join', 'compensate', 'branch'].includes(n.type))) {
    err(`${fname}: L2 不允许并行/汇合/补偿/分支`)
  }
  if (f.level === 'L3' && !nodes.some((n) => ['parallel', 'compensate'].includes(n.type))) {
    warn(`${fname}: L3 但未见并行或补偿，确认不是高估级别`)
  }
}

// 主文件必须能到达每条流程与工具
for (const [fname, f] of Object.entries(flows)) {
  const doc = f.doc || (fname === 'daily' ? '模式/日复盘.md' : fname === 'monthly' ? '模式/月复盘.md' : fname === 'weekly' ? '模式/周复盘.md' : null)
  if (doc && !body.includes(doc)) err(`SKILL.md 没有引用流程文档 ${doc}`)
}
for (const must of [mode === 'multi' ? 'flows.json' : 'workflow.json']) {
  if (!body.includes(must)) err(`SKILL.md 没有引用 ${must}`)
}

// sop 骨架与归属：任何 工作流/<非入口>/…/sop.md 都必须是某节点 doc；入口类不做节点绑定
const walk = (d) => has(d) ? fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]) : []
const sops = walk(path.join(root, '工作流')).filter((f) => f.endsWith('sop.md'))
for (const f of sops) {
  const r = rel(f)
  if (!r.startsWith('工作流/入口/') && !nodeDocs.has(r)) err(`${r}: 没有被任何流程节点引用`)
  const text = fs.readFileSync(f, 'utf8')
  const heads = [...text.matchAll(/^##\s+(.+)$/gm)].map((m) => m[1].trim())
  const missing = SECTIONS.filter((s) => !heads.some((h) => h.startsWith(s)))
  if (missing.length) err(`${r}: 缺少章节 ${missing.join(' / ')}`)
}

// 每条流程文档必须提到自己的停点编号
for (const [fname, f] of Object.entries(flows)) {
  const doc = f.doc
  if (!doc || !has(path.join(root, doc.split('#')[0]))) continue
  const text = fs.readFileSync(path.join(root, doc.split('#')[0]), 'utf8')
  for (const s of f.stops || []) if (!text.includes(s)) err(`${doc}: 没有提到停点 ${s}`)
}

console.log(`lint(orchestration): ${root}`)
console.log(`flows: ${names.map((n) => `${n}(${flows[n].nodes.length})`).join(' / ')}，sop ${sops.length}`)
for (const e of errs) console.log(`[ERROR] ${e}`)
for (const w of warns) console.log(`[WARN]  ${w}`)
console.log(`\n${errs.length} error(s), ${warns.length} warning(s)`)
process.exit(errs.length ? 1 : 0)
