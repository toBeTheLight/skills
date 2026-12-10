# 生成与自检

## 适用

- 树、节点与路径都被确认，需要落成 `nodes.json` 与单文件 HTML。
- 本工作流只生成与自检，不评审内容价值。

## 输入

- `target`、`tree`、`nodesDoc`、`paths`、`planApproved`。

## 产出

- `output`：`nodes.json`、`index.html`、必答项校验结果。

## 不适用

- 未获方案同意；先回方案确认。

## 前提、角色与安全

- 只写输出目录，不改来源。
- 渲染器与模板来自本 Skill 的 `assets/template.html`，不手写页面结构。

## 判据与约束

- `nodes.json` 的每个节点必须有 `id`、`title`、`scale`、`view`、`oneLine`、`boundary`、`contract`、`decisions`、`stop`。
- 每个叶子必须有 `stop`；每个节点必须有 `evidence` 或标为缺口。
- 每条路径的站点必须存在。
- 渲染是注入式：模板里只替换 `__DATA__`、`__N__`、`__P__` 三个占位符。

## 在制品

- 读：`target`、`tree`、`nodesDoc`、`paths`、`planApproved`。
- 写：`output`。

## 作业流程

### 1 写 nodes.json

- 输入：`nodesDoc`、`paths`。
- 动作：按模板落 `nodes.json`，节点顺序与树的遍历顺序一致，`children` 指向真实 id。
- 产出：`nodes.json`。
- 判定：存在指向不存在 id 的子节点 → 回本步修。
- 下一步：第 2 步。

### 2 注入模板

- 输入：`nodes.json`、`assets/template.html`。
- 动作：运行 `node scripts/build.mjs <教程目录>`，生成 `index.html`。
- 产出：`index.html`。
- 判定：占位符未替换 → 模板被改坏，回退模板。
- 下一步：第 3 步。

### 3 跑必答项校验

- 输入：`nodes.json`。
- 动作：运行 `node scripts/lint-nodes.mjs <教程目录>`，看 error 与 warn。
- 产出：校验结果。
- 判定：有 error → 回「写节点」或「路径与视图」修正；连续两次不过停止报告。
- 下一步：第 4 步。

### 4 收口

- 输入：校验结果与产物。
- 动作：把校验记录写进 `output`，标出仍存在的缺口。
- 产出：`output`。
- 判定：缺口影响主线（系统级或模块级）→ 回「写节点」 补，不带着缺口移交。
- 下一步：本工作流结束。

## 异常与失败返回

- 渲染出现空白页 → 检查 `nodes.json` 是否合法 JSON，再查根节点 id。
- 路径站点不存在 → 回「路径与视图」，不在渲染器里兜底。
- 必答项连续两次不过 → 停止，报告具体缺哪一项。

## 输出与痕迹

- `nodes.json`、`index.html`、校验日志；设计材料留在 `dev/`。

## 验收

- `lint-nodes.mjs` 0 error。
- `index.html` 可离线打开，面包屑与路径可用。
- 校验日志与缺口写进 `output`。

## 资源索引

| 阶段 | 读取 |
|---|---|
| 第 1 步 | `templates/nodes.json` |
| 第 2 步 | `assets/template.html` |
| 第 3 步 | `references/方法/节点必答项.md` |
