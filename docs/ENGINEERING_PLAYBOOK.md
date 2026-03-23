# ENGINEERING_PLAYBOOK — Short EUR 系统

Status: `ready_v1_5`

## 总原则

- 单一策略、单一方向、单一执行对象
- 先契约，后实现
- 先小步，后集成
- 先可审计，后可优化
- 默认自动运行分析链，不自动执行；人工只保留 `Gate Approval` 与 `Ticket Approval`

## 开发顺序

### Phase 0

- 文档冻结
- repo skeleton
- logging / test skeleton

### Phase 1

- 类型系统与字段契约
- 核心对象：
  - `CanonicalMarketContext`
  - `LSEGResearchSnapshot` / `IBKRExecutionSnapshot`
  - `EventDriverPack`
  - `RegimeDecision`
  - `EpisodeSnapshot`
  - `WatchlistItem`
  - `ResearchRiskTemplate`
  - `GatekeepingDecision`
  - `ExecutionRiskTicket`
  - `WorkflowBindingContract`

兼容命名若仍出现，只能按 mapping 理解：

- `SignalSnapshot` -> `LSEGResearchSnapshot`
- `ExecutionSnapshot` -> `IBKRExecutionSnapshot`
- `DriverPack` -> `EventDriverPack`
- `ThesisState / ThesisSnapshot` -> `EpisodeState / EpisodeSnapshot`

### Phase 2

- `M0 Data Adapter Layer`

### Phase 3

- `M1 Driver Pack`

### Phase 4

- `M1.5 Regime Layer`

### Phase 5

- `M2 Episode State Machine`

### Phase 6

- `M3 Mispricing & Watchlist Engine`

### Phase 7

- `M4 Research Risk Template`

### Phase 8

- `M5 Final Gatekeeping Engine`

### Phase 9

- `M6 Execution Risk Ticket`

### Phase 10

- 日志与 replay 体系

## 模块纪律

- `M0` canonical owner 是 `CanonicalMarketContext / m0_contract`
- `M1` canonical owner 是 `EventDriverPack / evidence_contract`
- `M1.5` 只能由研究层数据驱动
- `M2` canonical owner 是 `EpisodeSnapshot`，`ThesisState` 只能作为 compatibility alias
- `M3` canonical owner 是 `TacticalFairValueProxy`，不得重新把默认 production path 退回 `manual fair_value_estimate`
- `M3` 允许同一 regime 下多次开窗，但必须有新的 `window_generation_reason`
- `M4` canonical owner 是 `ExecutionReferenceZone`，不得把 `research_entry_zone` 当主 owner
- `M5` 只负责 timing，不得生成新的 regime thesis
- `M6` canonical owner 是 admission matrix，不得自动续票，不得自动 roll
- workflow canonical owner 是 `WorkflowBindingContract`，不得扩成第三审批点或自动执行

## compatibility / fallback 纪律

- compatibility surface 可以保留，但必须显式标记为 non-canonical
- fallback 只能作为例外路径，不得重新变成默认 production owner
- `fair_value_estimate` compatibility fallback 若保留，必须可被日志、测试、文档识别
- `EventOverride` 只允许作为 event bridge 例外路径，不允许补 market data
- `research_entry_zone`、`fair_value_proxy`、`ThesisState` 等 legacy 字段不得重新升格为 canonical owner

## PR 规则

每个 PR 只能属于一种类型：

- 基础设施 PR
- 单模块实现 PR
- 单模块修复 PR
- 测试补强 PR
- 日志/可观测性 PR
- 文档修订 PR

每个 PR 必须包含：

- 标题
- 变更说明
- 风险说明
- 测试证据
- 回滚说明

## 自检清单

### 契约

- 输入输出符合 `INTERFACE_CONTRACTS`
- 没有新增未批准字段
- `signal_object` 与 `execution_object` 仍显式区分
- canonical owner 与 compatibility surface 没有混淆

### 边界

- 当前模块只做自己的事
- 没有把研究层逻辑带进执行层
- 没有把执行层逻辑反带回 regime

### 测试

- 单元测试通过
- 相关集成测试通过
- 相关 replay 样例通过
- 阻断 / 降级路径被覆盖
- canonical path 与 compatibility/fallback path 都有明确覆盖

### 日志

- 新逻辑有结构化日志
- 错误有码
- override 有日志
- 无静默失败
- canonical vs compatibility/fallback 可区分
- legality / blocker / admission / workflow transition 可回放审计

### 文档

- `SSOT / INTERFACE / ACCEPTANCE / PLAYBOOK` 与当前实现 owner 一致
- 没有把 legacy 名称写成 canonical truth
- 没有把 `manual fair_value_estimate` 写成默认 production 输入

## 回滚要求

- 小步可逆
- 不破坏日志
- 不修改历史审计记录

关键回滚场景：

- `signal_object` 与 `execution_object` 映射被破坏
- M5 使用研究层延迟数据做最终 gatekeeping
- M6 在 `overall_gate=red` 时仍出票
- `regime_state` 被 M5/M6 反向覆盖
- 出现未批准的自动执行行为

## 最低日志集合

- `m0_context_boundary_log`
- `event_override_bridge_log`
- `m1_evidence_log`
- `regime_decision_log`
- `episode_state_transition_log`
- `m3_valuation_watchlist_log`
- `execution_reference_zone_log`
- `gate_decision_log`
- `ticket_admission_log`
- `workflow_binding_log`
