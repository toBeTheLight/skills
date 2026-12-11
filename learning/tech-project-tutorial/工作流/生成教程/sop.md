# 生成教程

## 适用

- 覆盖计划已获确认，需要生成 chapters.json 与教程 HTML。
- 本工作流只生成与重组，不新增事实。

## 输入

- `targetTutorial`、`coveragePlan`、`evidenceLedger`、`capabilityModel`、`planApproved`。

## 产出

- `output`：`chapters.json`、`sections/`、`figures.json`、`tutorial.html`、证据账本。

## 不适用

- 方案未获同意；先回方案确认。
- 章节或图仍缺证据；先回「教程建模」。

## 前提、角色与安全

- 只写输出目录，不改来源。
- 所有图内文字、章节与练习必须由证据填充；脚本里不得内置任何具体项目的图数据。

## 判据与约束

- 装配顺序固定：装配 → 渲染图 → 课程化 → 图文分工 → 去重 → 校验。
- 视觉按 `references/呈现/设计概念-技术蓝图.md` 的概念推导，令牌与组件见 `references/呈现/教程UI设计系统.md`；图内最小字号 14px，对比度 ≥4.5:1。
- 课程外壳内容全部来自 `chapters.json` 的 `course` 块，缺块时不生成学习路径与结课卡片。

## 在制品

- 读：`targetTutorial`、`coveragePlan`、`evidenceLedger`、`capabilityModel`、`planApproved`。
- 写：`output`。

## 作业流程

### 1 写 chapters.json

- 输入：`coveragePlan`。
- 动作：写 `shape`、`pack`（三件套，可选）、`course`（课程外壳，可选）与每章的目标、证据、下钻字段。
- 产出：`chapters.json`。
- 判定：章节与覆盖计划不一致 → 回本步对齐。
- 下一步：第 2 步。

### 2 装配 HTML

- 输入：`chapters.json` 与 `sections/` 片段。
- 动作：运行 `scripts/assemble_tutorial.py`，按 `assets/tutorial-template.html` 装配。
- 产出：初版 `tutorial.html`。
- 判定：占位符未替换、章节缺失 → 回本步修片段。
- 下一步：第 3 步。

### 3 渲染图

- 输入：`figures.json`。
- 动作：运行 `scripts/render_figures.py --base <out>/sections --spec figures.json`，按图元生成 SVG 并落位。
- 产出：含图的 HTML。
- 判定：图内文字溢出、图注缺失、viewBox 宽度不是 1000 → 回本步调图数据。
- 下一步：第 4 步。

### 4 课程化外壳

- 输入：含图 HTML 与 `chapters.json` 的 `course` 块。
- 动作：运行 `scripts/courseify.py` 加课程首页、阶段路径、章节头与结课标准。
- 产出：课程式 HTML。
- 判定：外壳文案与主题不符或出现其他教程的残留 → 停，检查 `course` 块，不在脚本里写死。
- 下一步：第 5 步。

### 5 图文分工与去重

- 输入：课程式 HTML。
- 动作：按顺序运行 `scripts/progressive_disclosure.py`、`scripts/figure_text_split.py`、`scripts/dedupe_ids.py`。
- 产出：定稿 HTML。
- 判定：去重后出现空章节或只剩表格 → 回本步，保留能说明因果的正文。
- 下一步：第 6 步。

### 6 输出账本

- 输入：定稿 HTML 与证据账本。
- 动作：把证据账本随包输出，标出仍为单源待核的条目。
- 产出：`output`。
- 判定：账本与正文引用对不上 → 回本步重挂。
- 下一步：本工作流结束。

## 异常与失败返回

- `chapters.json` 与 HTML 章节不一致 → 回第 1 步对齐，不手改 HTML。
- 来源 ID 在账本里不存在 → 回「事实挖掘」补条目。
- 图与正文不一致 → 回第 3 步以图为准修正文，或改图数据。

## 输出与痕迹

- `output` 写入目标目录；生成过程记录留在 `dev/`。

## 验收

- `chapters.json` 与 HTML 章节一一对应。
- 每张图有图注，viewBox 宽 1000，图内字号 ≥14px。
- 正文里每个事实都能回指账本条目。

## 资源索引

| 阶段 | 读取 |
|---|---|
| 第 2 步 | `assets/tutorial-template.html` |
| 第 3 步 | `references/呈现/教程UI设计系统.md`；图元库 `scripts/render_arch.py`、`scripts/render_diagrams.py` |
| 第 4 步 | `chapters.json` 的 `course` 块 |
| 全流程 | `references/呈现/设计概念-技术蓝图.md` |
