# draft

未验收、未发布的 Skill 草稿。**不在发布白名单里**，也不应该被任何地方引用。

## 当前草稿

| 目录 | 版本 | 级别 | 状态 |
|---|---|---|---|
| `agent-workspace-assessment/` | 0.2.0 | L2 | 结构校验通过，待一次真实评估验证 |
| `arch-drill-tutorial/` | 0.1.0 | L2 | 结构校验 0 error；渲染器与必答项校验已跑通，待一次真实系统验证 |

---

# arch-drill-tutorial

把一套系统做成以图为主的教程：一棵可下钻的架构树 + 三条跨层路径。

- 走法：接收与判级 → 建树 → 写节点 → 路径与视图 → **树方案确认** → 生成与自检 → 验收与打包 → **移交确认** → 移交
- 图：9 节点（7 program + 2 stop），11 个在制品字段
- 三问：边界 / 契约 / 演化；缺演化不给子节点
- 视图：structure / sequence / decision，一层一种
- 工具：`scripts/lint-nodes.mjs`（必答项与路径校验）、`scripts/build.mjs`（注入 `assets/template.html` 生成单文件 HTML）
- 原型来源：`D:\work\playground\tutorials\arch-graph`（18 节点、3 层、3 条路径的样例）

---

# agent-workspace-assessment

对一套让 Agent 干活的工程环境做体检，并按差距补最小脚手架。

- 走法：接收与边界 → 测试设计 → **方案确认** → 实测取证 → 计分与判级 →〔建设〕差距与建设方案 → 脚手架落地 → 报告生成 → **移交确认** → 归档移交
- 图：10 节点（7 program + 2 stop + 1 归档），13 个在制品字段
- 判据：四项否决 + 四层十六项（环境 / 地图 / 保真 / 硬约束），0/1/2 计分
- 计分器：`scripts/score.mjs`（Node，无依赖），退出码 0/1/3/4/5

## 依据来源

写清来源是为了两件事：判断这套判据**站不站得住**，以及知道**什么时候可以转正**。下面按可信度分三层，不用「据说」「业界普遍认为」这类无从追查的说法。

### 一手事实（可追到具体内容）

| 来源 | 提供了什么 | 位置 |
|---|---|---|
| Lauren Tan 在 AI insider 的分享（57 分钟） | 三根支柱：验证闭环、eval 维护技能、硬约束；feature map 的必要性；「最短路径即最佳路径」 | 本地逐字稿 `playground/transcripts/01-grokbot-21-agent-team.md`，原片 `youtube.com/watch?v=PcO998TSzIs` |
| pstack 开源仓库（MIT） | `create-verification-skill` 的 feature map 四段契约、`eval` 的盲测协议、`hillclimb` 的「一次一改 + 冻结测量 + 留或回滚」、规则强弱排序 | `github.com/cursor/plugins` → `pstack/` |
| 演讲幻灯片与工作坊记录（他人整理，非官方） | Dune 的五条规则、按阶段拦截表（编辑 / 构建 / 渲染启动 / lint / 测试）、规则该放哪一层的排序 | `github.com/cordrogue/agent-skills/blob/main/notes/dune-principles.md`（该笔记自称逐条对照过她本人推文与幻灯片） |

### 二手报道（只作旁证，不作依据）

- aisocratic、aiaulis、alphasignal 等几篇整理文，内容与一手一致处可采信。
- **但其中有一处明确错误**：有文章称「Dune 已随 pstack 开源」。她原话是这套框架更像一组理念、**不会**开源。凡与一手冲突处，以一手为准。

### 本 skill 自己的归纳（不是原文）

以下几处是**我的整理**，不是她说过的话，转正评审时应单独看：

| 内容 | 性质 | 为什么这么定 |
|---|---|---|
| 四层划分（环境 / 地图 / 保真 / 硬约束） | 归纳 | 她讲的是三根支柱（验证、eval、硬约束）；「地图」从验证技能里拆出来独立成层，因为它的失效方式和验证不同（漂移 vs 能力不足） |
| 四项否决 | 设计 | 「可撤销 / 隔离 / 权限 / 留痕」来自她讲的回滚、护栏、权限与审计，但「一票否决」这个机制是我加的 |
| 十六项的具体措辞与 0/1/2 口径 | 设计 | 原则有来源，粒度是我拆的 |
| 每层 8 分、23/32 定 L2 的阈值 | 假设 | 未经数据验证，属先验设定；真实评估若干次后应回看 |
| 建设的「一条链」结构 | 设计 | 判断「建设以评估为前置」，故不设第二条链 |

### 结构依据（怎么写成这个形状）

- `meta/workflow-skill-creator`：L2 定义（串行 + 停点 + 在制品契约）、12 节 SOP 骨架、SKILL.md 与 workflow.json 的一致性要求。
- `meta/workflow-skill-creator/scripts/lint-workflow-skill.mjs`：唯一的结构裁判，不通过不得转正。

### 前置产物

- 早期版本是一份纯文档清单：`D:\work\playground\agent-workspace-checklist.md`。
- 本 skill 是它的可执行化：把「填表打分」变成「取证 → 计分 → 判级 → 出报告 → 按差距建设」。

## 转正条件

四项全过才移出 `draft/`：

1. **真跑一次**：在一个真实环境上端到端走完，含 STOP-1 与 STOP-2 的真实确认；
2. **交付物过验收**：按 `references/验收/验收清单.md` 逐条自查通过；
3. **计分器经验证**：`scripts/score.mjs` 在真实取证数据上跑过，且分数与该环境的人工判断一致（不一致要说明是判据问题还是取证问题）；
4. **结构校验干净**：`lint-workflow-skill.mjs` 输出 0 error / 0 warning。

转正动作：移到 `meta/`（它是「怎么搭、怎么验」的工具，不属于学习材料）→ 更新本 README 的表格与 `SKILL.md` 版本号 → 记录验收日期与那次评估的对象。

## 已知局限

- 判据只经过一次设计推演，**没有跨项目统计**；阈值可能偏严或偏松。
- 每层等权（各 8 分）是简化，真实环境里「环境」层的权重可能更高。
- 只支持单环境；多子系统要拆成多次评估。
- 建设只覆盖「最小件」，不处理需要重构才能解决的短板（那类会写成「下一阶段」）。

## 校验

```bash
node ../meta/workflow-skill-creator/scripts/lint-workflow-skill.mjs agent-workspace-assessment
```

当前结果：0 error(s), 0 warning(s)。

## 约定

- 草稿可以改结构，但每次改完必须重跑上面那条校验；
- 草稿不写进发布清单之外的地方；
- 通过验收后再移出 `draft/`，不要留下两处同名副本。
