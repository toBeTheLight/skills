# 目标 Skill 结构

> 目标 Skill 是交付物。本文规定它的目录、两份入口（`SKILL.md` 与 `workflow.json`）、工作流骨架、在制品表、停点与打包；不规定具体业务内容。

## 适用

- S3 生成目标 Skill 时按本文落盘。
- 评审既有 Workflow Skill 时按本文查结构。

## 边界

- 节点语义与写冲突规则查《节点与在制品契约》；规则归属查《规则归属》。
- 不复制接口 schema，不规定业务判据。

## 1 目录

```text
<target-skill>/
├── SKILL.md              # 可执行投影：人读、Agent 执行
├── workflow.json         # 图的唯一事实源：节点、边、停点、在制品契约
├── 工作流/
│   └── <工序名>/
│       ├── sop.md        # 一段完整工序
│       └── scripts/      # 只服务本工序（按需）
├── references/           # 跨工序共享资料
├── dev/                  # 设计证据与验收材料，不发布
└── .publishfiles         # 发布白名单
```

约束：

- 执行单元统一叫「工作流」，目录名用业务动词 + 对象；不出现「业务程序 / workflow / module」等别名。
- 一个工作流 = 相邻两个停点之间的一段工序；有连续步骤才建 `sop.md`。
- 无连续步骤的标准、协议、方法放 `references/`，不单独成工作流。
- `dev/` 不进入运行包；`.publishfiles` 只列运行所需路径，且必须包含 `SKILL.md` 与 `workflow.json`。

## 2 `workflow.json` 字段

顶层：

| 键 | 必填 | 说明 |
|---|---|---|
| `name` | 是 | 与目录名、front matter `name` 一致 |
| `version` | 是 | 与 front matter 同步 |
| `level` | 是 | L1 / L2 / L3 |
| `entry` | 是 | 入口节点 id，通常是 S0 |
| `description` | 否 | 一句话说明图的性质 |
| `artifacts` | 是 | 在制品契约：字段 → `type` / `writer` / `readers` / `required` / `role` |
| `nodes` | 是 | 按执行顺序排列的节点数组 |

节点：

| 键 | 适用 type | 说明 |
|---|---|---|
| `id` | 全部 | 主文件里必须出现同名；stop 用 `STOP-<n>` |
| `type` | 全部 | program / stop / branch / parallel / join / compensate |
| `title` | 全部 | 业务动作名，非工程词 |
| `call` | program / compensate | `工作流/<名>/sop.md` |
| `writes` / `reads` | 除 compensate 外 | 必须与 `artifacts` 双向一致 |
| `requires` | stop | 确认状态字段名 |
| `children` / `join` / `over` / `maxConcurrency` | parallel | 子节点、汇合点、集合字段、并发上限 |
| `merge` / `onPartial` | join | all / any / quorum:n / partial |
| `guard` / `then` / `else` | branch | 守卫只能引用已声明字段 |
| `for` | compensate | 被补偿的不可逆节点 |
| `irreversible` / `externalWrite` / `idempotency` / `noCompensation` | program | 见《节点与在制品契约》第 5、6 节 |
| `condition` | program | 可选步骤的前置判据（引用字段）；不满足也要写空结果 |
| `verify` | gate | 验证命令；以 exit code 判定，通过写 `pass` |

`workflow.json` 不写接口 schema、不写话术、不写业务规则；它只描述「谁在什么顺序做什么、状态归谁」。

## 3 主文件骨架

| 顺序 | 章节 | 内容 |
|---|---|---|
| 1 | front matter | name、description（做什么 + 何时用 + 触发词） |
| 2 | 级别与图 | 一行级别；节点序列；并行与汇合；补偿位置 |
| 3 | 适用 / 输入 / 产出 / 不适用 | 何时用、要什么、给什么、不做什么 |
| 4 | 业务硬原则 | 权威层、并行写者、不可逆与停点 |
| 5 | 执行上报与数据获取 | 接平台时给协议入口；不接平台时写明并给产出定义 |
| 6 | 任务分流 | 诉求 → 路径 → 重入点 |
| 7 | 停点及话术 | 编号、位置、必须拿到什么、话术 |
| 8 | 在制品 | 与 `workflow.json` 同名的字段表 |
| 9 | 作业流程 | 每步只调一个工作流或一个停点；并行组写明子节点与汇合 |
| 10 | 重入路径 | 只写差异 |
| 11 | 对外口径 | 业务语言与术语边界 |
| 12 | 失败路由 | 回哪个节点或停止；补偿失败怎么办 |

硬规则：

- 主文件建议 ≤300 行，硬上限 500；
- 不写接口字段表、环境矩阵、检查表；
- 并行必须写成「P1 同时执行 S1 / S2 / S3，由 J1 汇合」，不允许把并行藏在一个步骤的句子里；
- 部分成功必须写交付口径与 `failedItems` 去向；
- 只有一套编号；分支写「从某步重入」。

## 4 工作流骨架

每个 `sop.md` 逐节一致：适用 / 输入 / 产出 / 不适用 / 前提角色与安全 / 判据与约束 / 在制品 / 作业流程 / 异常与失败返回 / 输出与痕迹 / 验收 / 资源索引。叶子步骤固定五字段：输入 → 动作 → 产出 → 判定 → 下一步。

规则：

- 工作流不跨停点；不引用其他工作流；不引用主文件停点编号（写业务条件）；
- 不在工作流里取得方案同意或发布授权；
- 并行子节点在各自 `sop.md` 里不写「等待另一个分支」——等待由汇合点承担；
- 本工作流的写集必须与 `workflow.json` 中该节点的 `writes` 一致。

## 5 在制品表

主文件里与 `workflow.json` 的 `artifacts` 一一对应：

| 字段 | 类型 | 写者 | 读集 | 必需 |
|---|---|---|---|---|
| `items` | array | S0 | P1 | 是 |
| `failedItems` | array | J1 | S4, S6 | 是 |

规则：下游读的字段必须有写者；一个字段只有一个写者；`failedItems` 是部分成功时的必备字段。

## 6 停点

- 有编号、位置、必须拿到什么、话术；只在主文件出现；
- 不可逆节点之前必须有停点；
- 模糊评价不算授权；方案同意不等于发布授权；
- 停点话术必须回答：改了什么、影响什么、风险、可选路径。

## 7 命名与拆分

- 目录与文档用中文；`sop.md` 小写；`scripts/`、`templates/` 保留英文；
- 工作流名 = 业务动词 + 对象；
- 一个业务目标一个 Skill；跨目标交平台编排；
- 单 `sop.md` 超过 100 行或主文件逼近 300 行时拆分；
- 分支与重入不是独立工作流。

## 8 发布包

- 运行包只含 `SKILL.md`、`workflow.json`、`工作流/`、`references/` 与必要脚本模板；
- `dev/`、凭据、源仓文件不入包；
- 白名单路径必须存在，否则打包失败；
- 包名与 `name` 一致；每次发布保留版本与回滚地址。

## 9 从图到文件

| 图里的东西 | 落到哪 |
|---|---|
| program 节点 | `工作流/<名>/sop.md` + 主文件一个步骤 |
| stop 节点 | 主文件停点表 + 步骤 + 话术 |
| parallel / join | 主文件「级别与图」与步骤说明；`failedItems` 进在制品表 |
| branch | 主文件任务分流或步骤判定；守卫字段进在制品 |
| compensate | 主文件失败路由 + 补偿工作流 |
| artifacts | 主文件在制品表 + 工作流的读写声明 |
| level | 主文件级别行 + `workflow.json` + 验收材料 |

## 合格判据

- `SKILL.md` 与 `workflow.json` 的节点、停点、字段三处一致；
- 每个节点都有落点，没有只在图里存在的东西；
- 并行与部分成功在主文件里读得出来，不需要打开 JSON；
- 运行包不含 `dev/`；白名单含两份入口。
