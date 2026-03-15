# ENGINEERING_PLAYBOOK — Short EUR 系统

Status: `ready`

## 1. 文档目的

本文件定义 **Short EUR 系统** 的工程落地方式。

它不是策略文档，也不是字段契约文档，而是告诉工程师和 Codex：

- 按什么顺序开发
- 每个 PR 应该怎么提交
- 每次提交前必须做哪些自检
- 发现问题后如何回滚
- 系统必须记录哪些日志

本文件默认配合以下文档一起使用：

- `PROJECT_BRIEF`
- `Short EUR 系统 Single Source of Truth v1`
- `INTERFACE_CONTRACTS`
- `ACCEPTANCE_TESTS`

若本文件与 SSOT 冲突，以 **SSOT** 为准。

## 2. 工程总原则

### 2.1 单一策略、单一方向、单一执行对象

本项目当前只服务：

- 策略：**Short EUR**
- 研究对象：**EUR/USD spot + OIS + EU/US rates**
- 执行对象：**EUR futures front contract**

禁止把当前项目扩展成：

- 多币种平台
- 通用 FX 平台
- 自动下单系统
- 组合优化系统
- 期权主执行框架

### 2.2 先契约，后实现

所有模块必须先以 `INTERFACE_CONTRACTS` 为边界实现。

不得先写逻辑、再补字段定义。

### 2.3 先小步，后集成

每次只做一个明确目标的小步 PR。

不要跨多个模块做大改。

### 2.4 先可审计，后可优化

日志、错误码、降级行为必须优先于“聪明逻辑”。

### 2.5 默认自动运行，人工仅保留两个审批点

人工交互只保留：

- `Gate Approval`
- `Ticket Approval`

工程实现不得额外增加新的人工表单与手填字段，除非先更新 SSOT。

## 3. 开发顺序

开发顺序固定如下，不允许跳序大范围并行：

### Phase 0 — 文档与仓库准备

目标：冻结边界、建立统一工程环境。

任务：

1. 冻结文档：
- `PROJECT_BRIEF`
- `SSOT`
- `INTERFACE_CONTRACTS`
- `ACCEPTANCE_TESTS`
- `ENGINEERING_PLAYBOOK`
2. 建立仓库基础目录
3. 建立统一配置、日志、测试骨架

交付物：

- repo skeleton
- config template
- logging skeleton
- test runner skeleton

### Phase 1 — 类型系统与字段契约落地

目标：先把“模块间怎么说话”固定下来。

任务：

1. 把 M0–M6 的输入输出写成类型/接口
2. 冻结核心对象：
- `SignalSnapshot`
- `ExecutionSnapshot`
- `DriverPack`
- `ThesisState`
- `WatchlistDecision`
- `ResearchTicketDraft`
- `GateDecision`
- `ExecutionRiskTicket`
3. 定义统一错误码与降级语义

交付物：

- `src/types/`
- `src/contracts/`
- 契约级单元测试

### Phase 2 — M0 Data Adapter Layer

目标：统一数据对象语言，解决最容易出错的问题：

**signal object ≠ execution object**

任务：

1. 建 LSEG adapter
2. 建 IBKR adapter
3. 统一输出 `SignalSnapshot` / `ExecutionSnapshot`
4. 显式计算：
- `signal_exec_basis`
- `basis_deviation_flag`
- `freshness_flag`

交付物：

- `M0` 实现
- adapter mocks
- adapter tests

### Phase 3 — M1 Event Driver Pack

目标：把 thesis 的事件驱动结构化，但不做交易结论。

任务：

1. 实现 OIS、spread、curve 相关计算
2. 生成：
- `curve_confirmation_flag`
- `iv_complacency_flag`
- `driver_snapshot_summary`
3. 定义缺字段降级规则

交付物：

- `M1` 实现
- 单元测试
- 样例 fixture

### Phase 4 — M2 Thesis State Machine

目标：把 thesis 变成事件状态机，不做常驻打分器。

任务：

1. 定义状态枚举
2. 实现迁移逻辑
3. 输出：
- `thesis_version_id`
- `thesis_expiry_hint`
- `state_transition_reason`
4. 支持人工 override 并强制写日志

交付物：

- `M2` 实现
- 状态迁移测试
- override 测试

### Phase 5 — M3 Mispricing & Watchlist Engine

目标：把“错价”量化，不再依赖口头判断。

任务：

1. 定义 `fair_value_proxy`
2. 定义 `price_vs_signal_gap`
3. 定义 `mispricing_score`
4. 定义进入/退出阈值
5. 自动生成 `watchlist_status`

交付物：

- `M3` 实现
- 回放样例测试

### Phase 6 — M4 Research Risk Template

目标：生成研究层预交易票，不碰实时执行。

任务：

1. 生成：
- `research_entry_zone`
- `research_invalidation`
- `thesis_invalidation`
- `event_invalidation`
- `research_soft_target`
- `ticket_validity_window`
2. 整合波动率到研究层风险草案

交付物：

- `M4` 实现
- draft tests
- research ticket fixtures

### Phase 7 — M5 Final Gatekeeping Engine

目标：使用 IBKR 实时数据完成最终 timing。

任务：

1. 用实时价格生成：
- `ta_signal`
- `price_action_signal`
- `overall_gate`
- `suggested_tier`
2. 实现自动降级规则：
- 事件过近
- 到期过近
- 实时价格偏离研究参考区过大
3. 接入人工：
- `approve / downgrade / reject`

交付物：

- `M5` 实现
- 实时 mock tests
- gate downgrade tests

### Phase 8 — M6 Execution Risk Ticket

目标：生成最终可执行但不自动下单的风险票据。

任务：

1. 输出：
- `entry_zone_final`
- `hard_stop_final`
- `soft_target_final`
- `position_tier`
- `price/thesis/event invalidation`
- `time_stop`
- `pre_event_reduce_rule`
- `post_event_add_rule`
2. 接入 `ticket_approval`

交付物：

- `M6` 实现
- 票据测试
- 风险预算测试

### Phase 9 — 日志与回放体系

目标：保证系统可审计、可复盘、可回滚。

任务：

1. 建立结构化日志
2. 建立正例/反例 replay fixtures
3. 打通最小端到端回放

交付物：

- `state_transition_log`
- `watchlist_change_log`
- `research_ticket_log`
- `gate_decision_log`
- `ticket_generation_log`
- `override_log`
- replay tests

## 4. PR 规则

### 4.1 一次 PR 只做一件事

每个 PR 只能属于以下一种类型：

- 基础设施 PR
- 单模块实现 PR
- 单模块修复 PR
- 测试补强 PR
- 日志/可观测性 PR
- 文档修订 PR

禁止：

- 一个 PR 同时做多个模块的大改
- 一个 PR 同时改契约、实现、测试、日志且无清晰分层
- 一个 PR 顺手扩展系统范围

### 4.2 每个 PR 必须包含

1. **标题**
   - 使用统一格式
   例如：`[M3] Implement mispricing score and watchlist thresholds`
2. **变更说明**
   - 改了什么
   - 没改什么
   - 为什么改
3. **风险说明**
   - 可能影响哪些模块
   - 是否影响字段契约
   - 是否影响历史样例
4. **测试证据**
   - 单元测试结果
   - 集成测试结果（若有）
   - replay 样例结果（若有）
5. **回滚说明**
   - 如何撤销这次变更
   - 回滚后系统回到哪个状态

### 4.3 PR 必须显式声明

- 是否改动 SSOT 相关边界
- 是否改动 `INTERFACE_CONTRACTS`
- 是否需要同步更新 `ACCEPTANCE_TESTS`

若答案为“是”，必须先更新文档，再允许合并代码。

### 4.4 不允许合并的情况

- 无测试
- 无风险说明
- 无回滚说明
- 与 SSOT 冲突
- 新增了未批准的人工输入点
- 把 gatekeeping 变成第二套 thesis 生成器

## 5. 自检步骤（工程师与 Codex 必做）

每次提交前，必须完成以下自检。

### 5.1 契约自检

- [ ] 输入输出是否完全符合 `INTERFACE_CONTRACTS`
- [ ] 是否引入了未批准的新字段
- [ ] 是否改动了字段语义
- [ ] `signal object` 与 `execution object` 是否仍显式区分

### 5.2 模块边界自检

- [ ] 当前模块是否只做了自己该做的事
- [ ] 有没有越权生成下游对象
- [ ] 有没有把研究层逻辑带入执行层
- [ ] 有没有把执行层逻辑带回研究层

### 5.3 测试自检

- [ ] 单元测试通过
- [ ] 相关集成测试通过
- [ ] 相关 replay 样例通过
- [ ] 阻断/降级路径被覆盖

### 5.4 日志自检

- [ ] 新增逻辑是否有结构化日志
- [ ] 错误是否有错误码
- [ ] override 是否有日志
- [ ] 没有静默失败

### 5.5 文档自检

- [ ] 代码行为是否仍与 SSOT 一致
- [ ] 若改动契约，是否同步更新 `INTERFACE_CONTRACTS`
- [ ] 若改动验收逻辑，是否同步更新 `ACCEPTANCE_TESTS`

## 6. 回滚要求

### 6.1 回滚原则

回滚必须是：

- 小步可逆
- 不依赖人工猜测
- 不破坏日志
- 不修改历史审计记录

### 6.2 每个 PR 必须提供回滚方案

最少写清楚：

1. 回滚方式

- revert commit
- feature flag off
- fallback to previous module version

2. 回滚影响

- 哪些模块受影响
- 哪些测试需要重跑

3. 回滚后预期状态

- 恢复到哪个版本
- 哪些能力会失效

### 6.3 哪些场景必须立即回滚

- 信号对象与执行对象映射被破坏
- M5 使用了研究层延迟数据做最终 gatekeeping
- M6 在 `overall_gate=red` 时仍生成可执行票据
- 契约字段语义被改坏，导致上下游不兼容
- 日志失真或丢失，导致不可审计
- 未批准新增自动执行行为

### 6.4 推荐回滚机制

- 以 PR 为最小回滚单元
- 对关键逻辑使用 feature flag
- 保留 replay fixtures 以验证回滚后是否恢复到正确行为

## 7. 日志要求

日志是强制要求，不是附加项。

当前系统至少需要以下 6 类结构化日志：

### 7.1 `state_transition_log`

记录：

- 上一个状态
- 新状态
- 迁移原因
- thesis version
- 是否 override

### 7.2 `watchlist_change_log`

记录：

- watchlist 状态变化
- 触发原因
- mispricing score
- time decay 影响

### 7.3 `research_ticket_log`

记录：

- research draft 生成时间
- validity window
- research entry zone
- invalidation
- event risk note

### 7.4 `gate_decision_log`

记录：

- `ta_signal`
- `price_action_signal`
- `overall_gate`
- `suggested_tier`
- `live_vs_research_deviation`
- `gate_approval`

### 7.5 `ticket_generation_log`

记录：

- 最终 entry / stop / target
- tier
- invalidation
- time stop
- event handling rule
- `ticket_approval`

### 7.6 `override_log`

记录所有人工 override：

- 哪个模块
- override 字段
- 原值
- 新值
- 原因
- 时间戳

## 8. 日志格式要求

### 每条日志必须包含

- `timestamp`
- `module_name`
- `thesis_version_id`（如适用）
- `source_tag`
- `event_type`
- `payload`

### 禁止

- 只写人类可读字符串，不写结构化字段
- 只写错误描述，不写错误码
- override 没有原因
- 用 print 代替正式日志

## 9. 工程目录建议

建议至少包含：

- `docs/`
- `src/adapters/`
- `src/modules/`
- `src/contracts/`
- `src/types/`
- `src/config/`
- `src/logging/`
- `tests/unit/`
- `tests/integration/`
- `tests/replay/`
- `scripts/`

## 10. 给 Codex 的工作规则

### 10.1 先读文档，再写代码

Codex 每次开始任务前，必须先读取：

1. `PROJECT_BRIEF`
2. `SSOT`
3. `INTERFACE_CONTRACTS`
4. `ACCEPTANCE_TESTS`
5. `ENGINEERING_PLAYBOOK`

### 10.2 不允许自作主张扩边界

Codex 不得擅自：

- 增加模块
- 增加人工输入点
- 把执行对象改成别的标的
- 把系统改成自动下单
- 把 TradingView 加回数据源

### 10.3 先契约，后实现，最后测试

Codex 每次任务顺序必须是：

1. 对照契约确认输入输出
2. 实现最小逻辑
3. 写或更新测试
4. 跑测试
5. 输出 PR 说明
6. 给出风险与回滚方式

### 10.4 遇到不明确时的默认行为

- 优先保守，不扩范围
- 不新增自由文本字段
- 不推翻 SSOT
- 必要时输出 `degraded_mode`，不要静默猜测

## 11. 最低交付纪律

### 每次提交必须至少满足

- [ ] 只改一个明确目标
- [ ] 有测试
- [ ] 有日志
- [ ] 有风险说明
- [ ] 有回滚说明
- [ ] 不违反 SSOT
- [ ] 不引入新的人工步骤

### 不满足上述任一项

- 不允许合并

## 12. 你作为工程师的最终工作方式

你不是在“自由开发一个策略系统”，而是在实现一个**已经冻结边界的工作流系统**。

因此每次工作都必须先问：

1. 这次改动属于哪个 phase？
2. 这次改动是否只影响一个模块？
3. 这次改动是否改变了接口契约？
4. 这次改动是否改变了审批点？
5. 这次改动是否有明确回滚路径？

只要有一个问题答案不清楚，就先停，不要写代码。

## 13. 一句话总结

**Short EUR 系统的工程落地方式是：先冻结边界与契约，再按 M0→M6 的顺序小步实现；每个 PR 只做一件事，先自检、再测试、后提交；所有关键状态必须可审计、可回滚、可拒绝。**
