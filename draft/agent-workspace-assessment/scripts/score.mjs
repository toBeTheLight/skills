#!/usr/bin/env node
/**
 * Agent 工作环境评估的计分器。
 *
 * 用法:
 *   node score.mjs <scorecard.json> [--json]
 *
 * 输入:
 * {
 *   "veto":   { "0.1": true, "0.2": true, "0.3": false, "0.4": true },
 *   "scores": { "1.1": 2, "1.2": 1, ... },
 *   "unverified": ["3.2", "3.4"],
 *   "covered_layers": [1, 2, 3, 4]
 * }
 *
 * 退出码: 0 可托付 / 1 辅助级 / 3 不可托付 / 4 评估不充分 / 5 输入错误
 */
import fs from 'node:fs'

const LAYERS = [
  [1, '环境', ['1.1', '1.2', '1.3', '1.4']],
  [2, '地图', ['2.1', '2.2', '2.3', '2.4']],
  [3, '保真', ['3.1', '3.2', '3.3', '3.4']],
  [4, '硬约束', ['4.1', '4.2', '4.3', '4.4']]
]
const VETO = ['0.1', '0.2', '0.3', '0.4']
const PRIORITY = ['0.1', '0.2', '0.3', '0.4', '1.3', '1.4', '2.1', '4.1', '4.2', '3.1', '3.3']

const args = process.argv.slice(2)
if (!args.length) {
  console.error('用法: node score.mjs <scorecard.json> [--json]')
  process.exit(5)
}
const asJson = args.includes('--json')
const file = args.find((a) => !a.startsWith('--'))

let data
try {
  data = JSON.parse(fs.readFileSync(file, 'utf8'))
} catch (e) {
  console.error(`读取失败: ${e.message}`)
  process.exit(5)
}

const veto = data.veto || {}
const scores = data.scores || {}
const unverified = new Set(data.unverified || [])
const covered = new Set((data.covered_layers || [1, 2, 3, 4]).map(Number))

for (const [k, v] of Object.entries(scores)) {
  if (![0, 1, 2].includes(Number(v))) {
    console.error(`[ERROR] ${k} 的分值必须是 0/1/2，实际 ${v}`)
    process.exit(5)
  }
}

const subtotal = {}
let total = 0
let denom = 0
for (const [idx, name, ids] of LAYERS) {
  if (!covered.has(idx)) continue
  const got = ids.reduce((s, i) => s + Number(scores[i] || 0), 0)
  subtotal[name] = got
  total += got
  denom += ids.length * 2
}

const vetoFailed = VETO.filter((k) => veto[k] !== true)
const vetoOk = vetoFailed.length === 0
const ratio = denom ? total / denom : 0
const unverifiedRatio = unverified.size / 16

let level
let reason
if (unverifiedRatio > 1 / 3) {
  level = '评估不充分'
  reason = '未验证项超过三分之一，只给范围结论'
} else if (!vetoOk) {
  level = '不可托付'
  reason = '否决项未全过，总分只作参考'
} else if (!denom) {
  level = '评估不充分'
  reason = '没有覆盖任何项'
} else if (ratio >= 23 / 32) {
  level = 'L2 可托付'
  reason = '四层齐全，人只看结果与例外'
} else if (ratio >= 13 / 32) {
  level = 'L1 辅助级'
  reason = '能分担，关键路径仍需人接力'
} else {
  level = 'L0 演示级'
  reason = '能跑给你看，人必须全程盯着'
}

const scored = new Set(Object.keys(scores))
const shortBoard = vetoOk
  ? PRIORITY.filter((i) => scored.has(i) && Number(scores[i]) <= 1).slice(0, 3)
  : vetoFailed.slice(0, 3)

const out = {
  subtotal,
  total,
  denom,
  ratio: Number(ratio.toFixed(3)),
  veto_failed: vetoFailed,
  unverified: [...unverified].sort(),
  level,
  reason,
  short_board: shortBoard
}

if (asJson) {
  console.log(JSON.stringify(out, null, 2))
} else {
  console.log(`覆盖层: ${[...covered].sort().join(',')}  分母: ${denom}`)
  for (const [k, v] of Object.entries(subtotal)) console.log(`  ${k}: ${v}`)
  console.log(`总分: ${total} / ${denom}  (${out.ratio})`)
  console.log(`否决: ${vetoOk ? '全过' : '未过 -> ' + vetoFailed.join(', ')}`)
  if (unverified.size) console.log(`未验证: ${[...unverified].sort().join(', ')}`)
  console.log(`判定: ${level} —— ${reason}`)
  if (shortBoard.length) console.log(`短板优先级: ${shortBoard.join(', ')}`)
}

if (level === '不可托付') process.exit(3)
if (level === '评估不充分') process.exit(4)
process.exit(level === 'L2 可托付' ? 0 : 1)
