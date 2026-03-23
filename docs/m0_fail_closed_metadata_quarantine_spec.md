# M0 Fail-Closed & Metadata Quarantine Spec

## 01. 文档目标

本文件定义一次针对 **M0（Data Adapter Layer）** 的专项整改，目标是把当前 M0 从“部分清理后的宽上下文边界”进一步收敛为：

- **严格 fail-closed 的 admission boundary**
- **metadata 与 canonical facts 明确隔离的 quarantine boundary**

本次整改不是为了增强策略，不是为了提升 fair value 模型，也不是为了扩展 workflow，而是为了解决两个核心问题：

1. **防止 metadata 再污染下游模块**
2. **当 IBKR 或 Workspace/LSEG 提供关键数据异常时，由 M0 直接阻断系统并输出结构化错误原因**

本文件与当前现状 backfill 配套使用：

- `docs/m0_current_state_spec_backfill.md`

---

## 02. 一句话定义

> 将 M0 升级为一个 **raw data ingress + validation gate + fail-closed admission boundary + metadata quarantine boundary**。

---

## 03. 背景与现状

根据当前 M0 current-state backfill，M0 已经具备了以下基础：

- canonical core 已存在：
  - `research_market_snapshot`
  - `execution_market_snapshot`
  - `integrity_contract`
- engine 已支持在 M0 处中止
- contract / quote quality 已部分结构化

但当前仍存在以下关键缺口：

### 3.1 metadata quarantine 只完成了一半

当前虽然 event 与 fair value 已从部分 market snapshot 主体中迁出，但：

- `event_context`
- `valuation_context`
- provider notes / fetch logs / assembly logs
- diagnostics / warnings / fallback annotations

仍然通过宽对象或兼容 surface 进入下游消费路径，存在继续污染 M1+ 模块的风险。

### 3.2 fail-closed 还不够严格

当前 M0 已能阻断部分情况，但仍有大量关键异常只会变成 warning / degraded / downstream red gate，而不会在 M0 直接中止系统。

### 3.3 fallback 仍会影响 canonical outputs

尤其是 quote fallback 目前虽已可见，但 fallback 后的执行价格仍会进入 canonical execution facts，被 basis、M5、M6 继续消费。

### 3.4 结构化错误 contract 尚不完整

当前错误处理中已有 `WorkflowRuntimeError` 与顶层 structured log，但还没有完整稳定的：

- source
- severity
- error_code
- field_path
- fail_closed
- retryable
- observed_at

这会限制回归、审计、告警与 owner-level review。

---

## 04. 本次整改目标

### 4.1 主目标

将 M0 调整为一个严格的边界层，只允许**通过校验的事实数据**进入下游主链。

### 4.2 子目标

#### 目标 A：Metadata Quarantine

确保 metadata、notes、diagnostics、warnings、provider messages、fallback 注释不再作为 canonical decision inputs 被下游模块消费。

#### 目标 B：Fail-Closed Admission

当 Workspace/LSEG 或 IBKR 的关键数据源出现关键错误、缺失、污染或不可用时，M0 必须直接阻断主链运行。

#### 目标 C：Structured Error Reporting

M0 必须输出结构化错误对象，让 owner、engine、observability、tests 都能明确知道：

- 哪个 source 出错
- 哪个字段出错
- 错误类型是什么
- 是否必须停止
- 是否可重试

---

## 05. 范围（In Scope）

### In Scope

- M0 输出 contract 调整
- metadata quarantine 策略
- structured error contract
- Workspace/LSEG fatal rule table
- IBKR fatal rule table
- engine 在 M0 处 abort 的行为定义
- Stage-level regression / replay / rollback

### Out of Scope

- 不重做 fair value 模型
- 不重写 M3 / M4 / M5 / M6 决策逻辑
- 不重做 workflow
- 不全面重写 raw provider adapter schema
- 不扩展 notifier / alerting 平台
- 不引入新的上游数据源

---

## 06. 设计原则

### 6.1 Facts / Metadata / Errors 三分离

M0 以后只能明确区分三类内容：

| 类别 | 含义 | 是否允许进入下游主链 |
|---|---|---|
| `facts` | 通过校验的研究与执行事实 | 允许 |
| `metadata` | provenance / notes / diagnostics / debug / warnings | 不允许直接进入主链 |
| `errors` | 结构化错误与阻断原因 | 只供 engine / observability / owner 使用 |

### 6.2 关键源异常时 fail-closed

只要关键输入不足以支撑后续估值 / 决策 / 执行参考，M0 必须在边界层阻断，而不是继续向下游输出“带污染或带缺陷的事实对象”。

### 6.3 不允许 metadata 冒充事实

不能再出现：

- provider warning 被 narrative 消费
- fallback 注释进入 gate summary
- metadata placeholders 被当成真实 context
- diagnostics 被当作 decision signal

### 6.4 错误必须结构化

禁止只报自由文本字符串。必须有稳定错误码与稳定字段结构。

### 6.5 engine 不能继续带病运行

M0 一旦进入 fatal state，engine 必须在 M0 处停止，不再继续运行 M1+ 模块，也不再继续生成伪决策产物。

---

## 07. 目标输出 contract

本次整改后的 M0 输出应收敛为 5 个层次：

### 7.1 `research_market_snapshot`

仅保留通过校验的研究事实字段，例如：

- spot
- OIS
- yields
- vol（如被认定为 canonical research fact）

### 7.2 `execution_market_snapshot`

仅保留通过校验的执行参考事实字段，例如：

- selected contract
- expiry
- days_to_expiry
- quote fields（仅在可作为 canonical execution fact 时保留）
- execution reference provenance（如必要）

### 7.3 `integrity_contract`

仅保留完整性 / admission 状态，例如：

- freshness status
- source availability
- schema validity
- contract suitability
- quote quality
- basis consistency
- admission status

### 7.4 `metadata_context`

单独隔离保存 metadata，例如：

- provider diagnostics
- provider notes
- raw warnings
- source hints
- fallback notes
- fetch logs
- assembly logs

**禁止 M1+ canonical decision surfaces 直接消费此对象。**

### 7.5 `error_contract`

新增结构化错误层，用于 fail-closed 与 observability。

---

## 08. Metadata Quarantine Spec

### 8.1 metadata 的定义

以下内容一律视为 metadata，不得直接进入下游 canonical inputs：

- notes
- warnings
- provider messages
- raw source diagnostics
- debug annotations
- fetch logs
- assembly logs
- fallback reason
- source-specific labels
- raw provenance detail（除非只作为观测/审计 sidecar）

### 8.2 metadata 的存放位置

metadata 只能存放于：

- `metadata_context`
- structured logs
- observability artifacts
- replay artifacts
- diagnostics readouts

### 8.3 metadata 禁止下传规则

M1 / M1.5 / M2 / M3 / M4 / M5 / M6 的 canonical decision input：

- 不得直接读取 `metadata_context`
- 不得直接读取 provider notes / warnings
- 不得直接把 fallback reason 拼入 canonical facts
- 不得把 metadata placeholders 当作真实 context 使用

### 8.4 当前污染类型需要重点阻断

至少重点检查并阻断以下路径：

1. event / valuation sidecar 被主链直接消费
2. provider warning / fetch_log 进入 narrative
3. quote fallback diagnostics 进入 execution facts 的主解释层
4. raw adapter default labels 被当成真实状态使用

---

## 09. Error Contract Spec

### 9.1 结构定义

建议新增统一错误结构，例如：

| 字段 | 说明 |
|---|---|
| `source` | `workspace` / `ibkr` / `m0_validator` / `engine` |
| `severity` | `fatal` / `degraded` / `info` |
| `error_code` | 稳定错误码 |
| `field_path` | 触发错误的字段路径 |
| `message` | 人类可读说明 |
| `provider_detail` | 原始 provider 信息 |
| `fail_closed` | 是否必须阻断 |
| `retryable` | 是否可重试 |
| `observed_at` | 时间戳 |

### 9.2 错误等级定义

#### `fatal`

关键源 / 关键字段不可用，不允许进入下游主链，engine 必须 abort。

#### `degraded`

可继续运行，但必须隔离为 metadata/observability，不能进入 canonical decision facts。

#### `info`

不影响运行，只用于诊断和追踪。

### 9.3 稳定错误码要求

每类 fatal error 必须有稳定错误码，便于：

- 回归测试
- 统计
- 文档化
- 告警
- owner review
- replay artifact 检索

---

## 10. Fail-Closed Admission Rule Table

### 10.1 Workspace / LSEG Fatal Rules

以下情况必须在 M0 直接阻断系统：

| 条件 | 级别 | 行为 |
|---|---|---|
| spot 缺失 | fatal | abort at M0 |
| OIS 关键字段缺失 | fatal | abort at M0 |
| 2Y / 10Y 关键字段缺失 | fatal | abort at M0 |
| research schema 解析失败 | fatal | abort at M0 |
| provider 返回空对象 / 非法对象 | fatal | abort at M0 |
| 关键数值无效（NaN / 非法类型 / 越界且不可解释） | fatal | abort at M0 |
| 时间戳明显过旧且不可接受 | fatal | abort at M0 |

### 10.2 可降级但不必停的 research 情况

默认应尽量少设 degraded 项。仅在明确不影响主链事实时允许：

| 条件 | 级别 | 行为 |
|---|---|---|
| 某些非关键辅助字段缺失（如可选 vol） | degraded | 记录 diagnostics，不阻断 |

### 10.3 IBKR Fatal Rules

以下情况必须在 M0 直接阻断系统：

| 条件 | 级别 | 行为 |
|---|---|---|
| selected contract 无法解析 | fatal | abort at M0 |
| contract selection 失败 | fatal | abort at M0 |
| `days_to_expiry` 命中硬阻断 | fatal | abort at M0 |
| execution quote 完全不可用 | fatal | abort at M0 |
| bid/ask/last 全缺失且无合法 canonical reference | fatal | abort at M0 |
| execution schema 解析失败 | fatal | abort at M0 |
| provider 返回错误 / session unavailable | fatal | abort at M0 |

### 10.4 当前需重新审视的边界项

以下状态是否升级为 fatal，需要本次整改中明确：

- `too_close_to_expiry`
- `roll_required`
- `quote fallback`
- `basis deviation`
- `research stale`
- `execution stale`

---

## 11. Quote Fallback Policy

### 11.1 核心原则

quote fallback 不能再只是“可见但继续进入 canonical execution fact”。
必须明确：

- 哪些 fallback 仍可视作 canonical execution reference
- 哪些 fallback 只能保留在 metadata
- 哪些 fallback 一旦触发就必须 abort

### 11.2 本次建议

对 execution reference 影响实质性的 quote fallback，应优先倾向：

- **fatal**：如果 fallback 无法提供真实、可接受的 execution reference
- **degraded only**：仅当 fallback 不会进入 canonical price fields，而只作为 metadata/diagnostics 被保存

### 11.3 需要明确的规则

至少必须回答：

1. fallback 后的 bid/ask/last 是否仍属于 canonical execution fact？
2. fallback 是否允许 basis / M5 / M6 继续消费？
3. fallback 触发时是否应直接中止而不是向下游继续输出？

---

## 12. Engine Abort Spec

### 12.1 目标行为

engine 在接收到 M0 输出后，必须先检查：

- `integrity_contract.admission_status`
- `error_contract` 中是否存在 `fatal` 且 `fail_closed=true`

若命中：

- 立即停止后续模块
- 输出 top-level failure artifact
- structured log 记录 abort 原因
- 不再继续生成 M1+ 正常模块输出

### 12.2 顶层输出建议

建议新增：

| 字段 | 说明 |
|---|---|
| `engine_run_status` | `aborted_at_m0` / `continued` |
| `engine_abort_reason` | 人类可读原因 |
| `engine_abort_source` | `workspace` / `ibkr` / `m0_validator` |
| `engine_abort_error_code` | 稳定错误码 |

### 12.3 禁止行为

- 禁止 fatal path 继续进入 M1+ 生成伪输出
- 禁止把 M0 fatal 降级成后续 gate 红灯解释
- 禁止 engine 忽略 M0 fatal 继续跑 replay 正常路径

---

## 13. 兼容与迁移策略

### 13.1 兼容原则

本次整改不要求一次性删除所有 compatibility surfaces，但必须做到：

- 兼容层不再污染 canonical decision chain
- 兼容层只用于过渡读取 / observability / replay 比对
- 所有 compatibility 使用点必须显式列出

### 13.2 需要列清的兼容债务

至少包括：

- event / valuation sidecar 的遗留读取点
- legacy snapshot alias 读取点
- quote fallback 仍进入 canonical path 的历史逻辑
- raw provider schema 中仍保留的旧字段

---

## 14. 工程任务拆解

### Task 1 — M0 Fail-Closed & Metadata Quarantine Boundary Spec

先冻结边界 spec，不先改代码。

#### 交付物

- `docs/m0_fail_closed_metadata_quarantine_spec.md`

### Task 2 — Metadata Quarantine Implementation

将 metadata 从 canonical facts 中完全隔离。

#### 交付物

- 代码修改
- `docs/m0_metadata_quarantine_readout.md`
- before/after 消费路径对比

### Task 3 — Structured Error Contract Implementation

新增统一结构化错误层。

#### 交付物

- 代码修改
- `docs/m0_error_contract_readout.md`
- 错误码表

### Task 4 — Workspace/LSEG Fatal Rule Implementation

把 research provider 的 fatal rule table 落地。

#### 交付物

- 代码修改
- `docs/m0_workspace_fatal_rules_readout.md`
- fatal replay 样例

### Task 5 — IBKR Fatal Rule Implementation

把 execution provider 的 fatal rule table 落地。

#### 交付物

- 代码修改
- `docs/m0_ibkr_fatal_rules_readout.md`
- fatal replay 样例

### Task 6 — Engine Abort at M0

让 engine 在 M0 处严格 abort。

#### 交付物

- 代码修改
- `docs/engine_abort_at_m0_readout.md`
- 顶层 failure artifact 样例

### Task 7 — Regression / Replay / Rollback

验证本次专项整改。

#### 交付物

- `docs/m0_fail_closed_regression_readout.md`

#### 必须验证

1. metadata 不再进入下游 canonical input
2. Workspace 关键字段缺失会直接 abort
3. IBKR 关键 execution reference 异常会直接 abort
4. quote fallback 不再隐式进入主链或被清晰裁定
5. error code 稳定
6. engine 不再生成 M1+ 伪输出
7. rollback 可用

---

## 15. 验收标准（Owner Acceptance Criteria）

只有满足以下条件，本次专项整改才算完成：

1. **metadata 已隔离**
   - M1+ canonical inputs 不再直接消费 metadata_context / notes / diagnostics

2. **Workspace 关键字段异常会直接停机**
   - spot / OIS / yields 缺失直接 abort at M0

3. **IBKR 关键 execution 异常会直接停机**
   - contract / quote / expiry fatal case 直接 abort at M0

4. **错误已结构化**
   - 具备 source / severity / error_code / field_path / fail_closed

5. **engine 已实现 M0 abort**
   - fatal path 不再继续生成后续模块结果

6. **quote fallback 策略已明确**
   - 不再“透明化但继续污染”，而是有清晰 canonical / degraded / fatal 定义

7. **regression 与 rollback 证据齐全**
   - fatal replay 样例、正常 replay 样例、回滚命令与回滚验证结果齐全

---

## 16. 风险点

### 风险 1：一次性清理过多 compatibility surfaces

可能导致下游模块被大面积破坏。应先 quarantine，再逐步删除。

### 风险 2：fail-closed 过紧导致系统过度中止

fatal rule table 必须按关键字段与关键源谨慎定义，避免把纯 diagnostics 也升级成 fatal。

### 风险 3：structured error contract 与旧异常处理并存

需要明确新旧异常路径关系，避免双轨制混乱。

### 风险 4：quote fallback 政策不清

如果不明确定义，仍会回到“虽然透明但仍然污染 canonical outputs”的旧问题。

---

## 17. 回滚方案

### 17.1 回滚原则

本次整改必须按任务粒度拆分 commit / PR，不允许大杂烩提交。

### 17.2 最低回滚能力

至少可以独立回滚：

1. metadata quarantine
2. error contract
3. Workspace fatal rules
4. IBKR fatal rules
5. engine abort 行为

### 17.3 回滚验证

必须提供：

- rollback 命令
- rollback 后运行结果
- 与整改前 baseline 的对照说明

---

## 18. MVP 完成定义

本次专项整改的 MVP 完成线为：

1. M0 facts / metadata / errors 三分离成立
2. Metadata 不再直接下传 M1+
3. Workspace / IBKR 的关键 fatal cases 会在 M0 中止系统
4. engine 能明确输出 `aborted_at_m0`
5. 错误 contract 可供测试、审计、日志消费
6. fatal / degraded / info 的最小分层已经建立

---

## 19. 给工程师 / Codex 的交付清单

请按以下顺序提交：

1. `docs/m0_fail_closed_metadata_quarantine_spec.md`
2. `docs/m0_metadata_quarantine_readout.md`
3. `docs/m0_error_contract_readout.md`
4. `docs/m0_workspace_fatal_rules_readout.md`
5. `docs/m0_ibkr_fatal_rules_readout.md`
6. `docs/engine_abort_at_m0_readout.md`
7. `docs/m0_fail_closed_regression_readout.md`
8. rollback 证明

---

## 20. 最终执行要求

请严格按以下方式执行：

1. 先提交 spec/readout，再提交代码
2. 本轮只做 M0 fail-closed 与 metadata quarantine，不扩展 fair value / decision / workflow
3. 每个任务独立 commit / PR
4. 未完成 owner 审批，不进入下一任务
5. 不允许继续把 metadata、fallback、provider diagnostics 混入 canonical facts
