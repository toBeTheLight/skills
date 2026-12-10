import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const __dirname = dirnameSafe(fileURLToPath(import.meta.url))
const META_ROOT = path.resolve(__dirname, '../..')
const LINT_SCRIPT = path.join(META_ROOT, 'scripts/lint-workflow-skill.mjs')

function dirnameSafe (p) {
  return path.dirname(p)
}

function runLint (dir) {
  try {
    const stdout = execFileSync(process.execPath, [LINT_SCRIPT, dir], {
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe']
    })
    return { status: 0, stdout }
  } catch (err) {
    return { status: err.status ?? 1, stdout: String(err.stdout || '') + String(err.stderr || '') }
  }
}

function createTempSkill (mutate) {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'wf-lint-'))
  const skillDir = path.join(base, 'demo-skill')
  fs.mkdirSync(path.join(skillDir, '工作流/执行'), { recursive: true })
  fs.mkdirSync(path.join(skillDir, 'references'), { recursive: true })

  fs.writeFileSync(
    path.join(skillDir, '.publishfiles'),
    'SKILL.md\nworkflow.json\n工作流/\nreferences/\n'
  )
  fs.writeFileSync(
    path.join(skillDir, 'workflow.json'),
    JSON.stringify({
      name: 'demo-skill',
      version: '0.1.0',
      level: 'L1',
      entry: 'S0',
      phases: [{ id: 'P1', title: '阶段一', nodes: ['S0'] }],
      artifacts: {
        result: { type: 'object', writer: 'S0', readers: [], required: true }
      },
      nodes: [
        {
          id: 'S0',
          type: 'program',
          title: '执行主任务',
          call: '工作流/执行/sop.md',
          writes: ['result'],
          reads: []
        }
      ]
    }, null, 2)
  )
  fs.writeFileSync(
    path.join(skillDir, 'SKILL.md'),
    `---
name: demo-skill
description: "演示单步工作流 Skill"
---

# 演示

级别：L1。

## 适用
- 演示

## 在制品
| 字段 | 写者 |
|---|---|
| \`result\` | S0 |

## 作业流程
### S0 执行主任务
- 动作：调用 \`工作流/执行/sop.md\`，参考 \`references/guide.md\`。

## 失败路由
- 失败停止。
`
  )
  fs.writeFileSync(
    path.join(skillDir, '工作流/执行/sop.md'),
    `# 执行主任务
## 适用
- 适用
## 输入
- 无
## 产出
- \`result\`
## 不适用
- 无
## 前提、角色与安全
- 无
## 判据与约束
- 无
## 在制品
- 写：\`result\`
## 作业流程
### 1 动作
- 输入：无
- 动作：执行
- 产出：\`result\`
- 判定：通过
- 下一步：结束
## 异常与失败返回
- 失败停止
## 输出与痕迹
- 产出 \`result\`
## 验收
- 通过
## 资源索引
- \`references/guide.md\`
`
  )
  fs.writeFileSync(path.join(skillDir, 'references/guide.md'), '# 指南\n\n参考说明。\n')

  if (mutate) mutate(skillDir)
  return { base, skillDir }
}

test('workflow-skill-creator 自身与 examples/batch-price-change 均 0 error / 0 warning', () => {
  const selfRes = runLint(META_ROOT)
  assert.equal(selfRes.status, 0, selfRes.stdout)
  assert.match(selfRes.stdout, /0 error\(s\), 0 warning\(s\)/)

  const exRes = runLint(path.join(META_ROOT, 'examples/batch-price-change'))
  assert.equal(exRes.status, 0, exRes.stdout)
  assert.match(exRes.stdout, /0 error\(s\), 0 warning\(s\)/)
})

test('合法最小 Skill（含 phases）通过校验', () => {
  const { base, skillDir } = createTempSkill()
  try {
    const res = runLint(skillDir)
    assert.equal(res.status, 0, res.stdout)
    assert.match(res.stdout, /0 error\(s\), 0 warning\(s\)/)
  } finally {
    fs.rmSync(base, { recursive: true, force: true })
  }
})

test('拦截 Markdown 断链与运行文档反链 dev/ 具体文件', () => {
  const { base, skillDir } = createTempSkill((dir) => {
    const p = path.join(dir, 'SKILL.md')
    fs.appendFileSync(
      p,
      '\n参考 `references/missing.md` 与 `dev/design-note.md`。\n'
    )
  })
  try {
    const res = runLint(skillDir)
    assert.equal(res.status, 1)
    assert.match(res.stdout, /断链引用 references\/missing\.md/)
    assert.match(res.stdout, /运行文档不得引用 dev\/ 下具体文件/)
  } finally {
    fs.rmSync(base, { recursive: true, force: true })
  }
})

test('支持同工作流目录内互斥/轻重子文档，并拦截其内部违规（STOP 编号 / 跨工作流）', () => {
  const { base, skillDir } = createTempSkill((dir) => {
    fs.writeFileSync(
      path.join(dir, '工作流/执行/快速路径.md'),
      '# 快速路径\n\n执行后进入 STOP-1。\n'
    )
    const sopPath = path.join(dir, '工作流/执行/sop.md')
    fs.appendFileSync(sopPath, '\n- 快速路径：`工作流/执行/快速路径.md`\n')
  })
  try {
    const res = runLint(skillDir)
    assert.equal(res.status, 1)
    assert.match(res.stdout, /工作流\/执行\/快速路径\.md: 工作流不得引用主文件停点编号/)
    assert.doesNotMatch(res.stdout, /孤儿文档/)
  } finally {
    fs.rmSync(base, { recursive: true, force: true })
  }
})

test('拦截 SOP 写集与 workflow.json 不一致、phases 覆盖不全、以及超长查表无跳查 warn', () => {
  const { base, skillDir } = createTempSkill((dir) => {
    const sopPath = path.join(dir, '工作流/执行/sop.md')
    fs.writeFileSync(
      sopPath,
      fs.readFileSync(sopPath, 'utf8').replace('- 写：`result`', '- 写：`result`、`ghostField`')
    )
    const wfPath = path.join(dir, 'workflow.json')
    const wf = JSON.parse(fs.readFileSync(wfPath, 'utf8'))
    wf.phases = [{ id: 'P1', title: '空阶段', nodes: ['NON_EXIST'] }]
    fs.writeFileSync(wfPath, JSON.stringify(wf, null, 2))

    const longRef = '# 大查表\n\n' + Array.from({ length: 260 }, (_, i) => `条目 ${i}`).join('\n')
    fs.writeFileSync(path.join(dir, 'references/guide.md'), longRef)
  })
  try {
    const res = runLint(skillDir)
    assert.equal(res.status, 1)
    assert.match(res.stdout, /未归属本节点的字段 ghostField/)
    assert.match(res.stdout, /phase P1 引用了不存在的节点：NON_EXIST/)
    assert.match(res.stdout, /主链节点 S0 未被任何 phase 覆盖/)
    assert.match(res.stdout, /顶部缺少按需跳查导览/)
  } finally {
    fs.rmSync(base, { recursive: true, force: true })
  }
})
