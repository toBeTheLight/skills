---
name: batch-price-change
displayName: "批量改价（L3 示例）"
version: "0.1.0"
scenario: "示例：批量改价的结构与图，用于演示 L3 写法"
description: "L3 结构示例：批量对象、双源并行校验、部分成功、发布授权与撤回补偿。仅作模板参考，不含真实接口与判据。"
---

# 批量改价（L3 示例）

本文件只做编排。图的唯一事实源是 `workflow.json`。示例不含真实接口与业务判据，使用时替换。

## 级别与图

级别：L3。

```text
S0 读取清单 → P1 并行（S1 价格校验 / S2 库存校验 → J1 汇合） → STOP-1 方案确认
→ S3 生成草案 → STOP-2 发布授权 → S4 提交发布（不可逆） → C1 撤回（失败时） → S5 记录观测
```

- 并行：P1 同时执行 S1 / S2，由 J1 汇合（merge = partial）。
- 部分成功：失败对象进 `failedItems`，只对通过对象出方案。
- 补偿：C1 撤回 S4 的提交；补偿失败由 S5 记录并升级给人。

## 在制品

| 字段 | 类型 | 写者 | 读集 | 必需 |
|---|---|---|---|---|
| `items` | array | S0 | S1, S2 | 是 |
| `idempotencyKey` | string | S0 | S4 | 是 |
| `priceCheck` | object | S1 | J1 | 是 |
| `stockCheck` | object | S2 | J1 | 是 |
| `validation` | object | J1 | STOP-1 | 是 |
| `failedItems` | array | J1 | STOP-1, S3 | 是 |
| `planApproved` | boolean | STOP-1 | S3 | 是 |
| `drafts` | array | S3 | STOP-2, S4 | 是 |
| `publishApproved` | boolean | STOP-2 | S4 | 是 |
| `publishedVersion` | object | S4 | C1, S5 | 是 |
| `rollbackResult` | object | C1 | S5 | 否 |
| `audit` | object | S5 | — | 是 |

## 作业流程

### S0 读取待改价清单

- **输入**：筛选条件。
- **动作**：调用 `工作流/读清单/sop.md`。
- **产出**：`items`、`idempotencyKey`。
- **判定**：清单为空 → 停止并告知。
- **下一步**：P1。

### P1 双源并行校验

- **输入**：`items`。
- **动作**：同时执行 S1 / S2，各自只写自己的结果字段。
- **产出**：`priceCheck`、`stockCheck`，等 J1 汇合。
- **判定**：单源失败 → 由 J1 按 partial 处理。
- **下一步**：J1。

### S1 价格校验

- **输入**：`items`。
- **动作**：调用 `工作流/价格校验/sop.md`；由 P1 并行调度。
- **产出**：`priceCheck`。
- **判定**：区间外或促销冲突 → 记入失败项，不阻断其他对象。
- **下一步**：J1。

### S2 库存校验

- **输入**：`items`。
- **动作**：调用 `工作流/库存校验/sop.md`；由 P1 并行调度。
- **产出**：`stockCheck`。
- **判定**：库存不足 → 记入失败项，不阻断其他对象。
- **下一步**：J1。

### J1 校验汇合

- **输入**：`priceCheck`、`stockCheck`。
- **动作**：合并结果；失败对象写入 `failedItems`。
- **产出**：`validation`、`failedItems`。
- **判定**：全部失败 → 停止；部分失败 → 继续但只覆盖通过对象。
- **下一步**：STOP-1。

### STOP-1 方案确认

- **输入**：`validation`、`failedItems`。
- **动作**：讲清涉及对象、价格变化、被排除对象与原因，等明确同意。
- **产出**：`planApproved`。
- **判定**：未获同意 → 停止，不改草案。
- **下一步**：S3。

### S3 生成变更草案

- **输入**：`planApproved`、`failedItems`。
- **动作**：调用 `工作流/生成草案/sop.md`。
- **产出**：`drafts`。
- **判定**：草案与清单不一致 → 回到本步重生成。
- **下一步**：STOP-2。

### STOP-2 发布授权

- **输入**：`drafts`。
- **动作**：呈现即将生效的版本与影响面，等发布授权。
- **产出**：`publishApproved`。
- **判定**：未获授权 → 不提交。
- **下一步**：S4。

### S4 提交发布

- **输入**：`publishApproved`、`idempotencyKey`、`drafts`。
- **动作**：调用 `工作流/提交发布/sop.md`；失败走 C1。
- **产出**：`publishedVersion`。
- **判定**：失败或超时 → 按失败路由，不重复提交。
- **下一步**：S5；失败时 C1。

### C1 撤回提交

- **输入**：`publishedVersion`。
- **动作**：调用 `工作流/撤回提交/sop.md`。
- **产出**：`rollbackResult`。
- **判定**：撤回失败 → 保留现场并升级给人。
- **下一步**：S5。

### S5 记录与观测

- **输入**：`publishedVersion`、`rollbackResult`。
- **动作**：调用 `工作流/记录观测/sop.md`。
- **产出**：`audit`。
- **判定**：记录失败不影响主流程，但必须告警。
- **下一步**：结束。

## 失败路由

| 情况 | 口径 |
|---|---|
| 部分对象失败 | 进 `failedItems`，方案只覆盖通过对象 |
| 提交失败 | 停止，不重复提交；需要时触发 C1 |
| 补偿失败 | 保留现场，升级给人，记录到 `audit` |
| 版本冲突 | 重新读取后回到 S3 |
