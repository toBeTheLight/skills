# skills

可复用的 Agent Skill 集合。按**用途分类**，一级目录即分类。

## 目录

| 分类 | Skill | 说明 |
|---|---|---|
| `learning/` | `arch-drill-tutorial` | 面向代码库或系统：先定位体量与动态层级，构建纯静态架构树（三问：边界 / 契约 / 演化）+ 置顶动态路径（核心机制 / 任务排障），生成单文件交互式下钻 HTML 教程 |
| `learning/` | `tech-project-tutorial` | 把代码、文档、配置等来源挖成证据账本与能力模型，再生成章节式能力教程 HTML：13 类事实、双源交叉、下钻地图、图文分工 |
| `meta/` | `workflow-skill-creator` | 把一段业务作业编排成 Workflow Skill：先排分流表定骨架、按 L1/L2/L3 标复杂度，产出 SKILL.md + workflow.json + 工作流 SOP 包，并用 lint 判结构与图的一致性 |
| `draft/` | `agent-workspace-assessment` | 孵化中或暂迁回打磨的草稿（不在正式发布列表内，详见 [`draft/README.md`](draft/README.md)） |

## 约定

1. **目录只做分类，身份是 `name`**：`SKILL.md` 的 `name` 必须等于自身目录名；不同分类下也不允许同名。
2. **分类只有一级**，新增分类要同时更新本文件。
3. **按“干什么”分类**，不按项目或人分类（`learning`、`meta`、`trading` 这类稳定，`project-a` 会腐化）。
4. 每个 skill 自包含：`SKILL.md`、`workflow.json` 或 `flows.json`、`工作流/`、`references/`、`scripts/`；`dev/` 与临时产物不进包。

## 校验

```bash
# 单图或多流程（N=1 也走这条）
node meta/workflow-skill-creator/scripts/lint-multi-flow.cjs learning/arch-drill-tutorial

# 单图专用（更严，含在制品读写一致性）
node meta/workflow-skill-creator/scripts/lint-workflow-skill.mjs learning/arch-drill-tutorial
```
