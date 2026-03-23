# SSOT v1.5

Status: `ready_v1_5`

## 顶层定义

Short EUR 系统不再把整套流程定义为单轮 `event-driven thesis`，而是升级为：

- 边界层：`CanonicalMarketContext`
- 证据层：`EventDriverPack`
- 上层：`RegimeDecision`
- 中层：`EpisodeState / EpisodeSnapshot`
- 下层：`WatchlistItem / ResearchRiskTemplate / GatekeepingDecision / ExecutionRiskTicket`
- workflow 层：`WorkflowBindingContract`

系统仍保持以下边界不变：

- 单一策略：`Short EUR`
- 单一研究对象：`EUR/USD spot + OIS + EU/US rates`
- 单一执行对象：`EUR futures front contract`
- 双数据层：`LSEG delayed research` 与 `IBKR realtime execution`
- 双审批点：`Gate Approval` 与 `Ticket Approval`
- 不自动下单
- 强制保留 `signal_object != execution_object`

## 核心对象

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

兼容命名仍允许存在，但不再是 canonical owner：

- `SignalSnapshot` -> `LSEGResearchSnapshot`
- `ExecutionSnapshot` -> `IBKRExecutionSnapshot`
- `DriverPack` -> `EventDriverPack`
- `ThesisState / ThesisSnapshot` -> `EpisodeState / EpisodeSnapshot`
- `WatchlistDecision` -> `WatchlistItem`
- `ResearchTicketDraft` -> `ResearchRiskTemplate`
- `GateDecision` -> `GatekeepingDecision`

## 模块定义

### M0 Data Adapter Layer

- canonical owner: `CanonicalMarketContext`
- canonical surface: `m0_contract`
- compatibility surfaces: `signal_exec_basis / basis_deviation_flag / research_stale / execution_stale / snapshot_assembly_log`
- `EventOverride` 仅作为 live event bridge 例外路径保留
- `fair_value_estimate` 不属于 M0 production path，也不是 live market data bridge

### M1 Driver Pack

- canonical owner: `EventDriverPack`
- canonical surface: `evidence_contract`
- 结构化 OIS、spread、curve、vol driver
- 不直接输出 regime / episode / workflow 结论
- `driver_strength_score / euro_bearish_score` 若保留，仅作为 compatibility helper

### M1.5 Regime Layer

- canonical owner: `RegimeDecision`
- canonical surface: `decision_contract`
- 输出 `short_eur_favorable / neutral / short_eur_invalid`
- 只能由研究层数据驱动
- 不得被 M5/M6 的实时价格反向覆盖

### M2 Episode State Machine

- canonical owner: `EpisodeSnapshot`
- 只表达当前 regime 下的一次可交易窗口
- 不是长期环境判断器
- 允许 `EPISODE_EXHAUSTED` 后在同一 regime 下合法 reseed
- `ThesisState / ThesisSnapshot` 若保留，仅作为 compatibility alias

### M3 Mispricing & Watchlist Engine

- canonical owner: `TacticalFairValueProxy`
- canonical valuation surface: `tactical_fair_value_proxy`
- 量化 regime-aware 的错价窗口
- 允许同一 regime 下多次重新开窗
- 低波动率只能增强窗口，不得替代主驱动
- `fair_value_proxy` 若保留，仅作为 compatibility output
- `fair_value_estimate` 若触发，只能作为 compatibility fallback，不再是默认 production owner

### M4 Research Risk Template

- canonical owner: `ExecutionReferenceZone`
- canonical zone surface: `execution_reference_zone`
- 只负责研究层预交易票
- 必须区分 `research / episode / regime / event` 失效逻辑
- `research_entry_zone` 若保留，仅作为 compatibility mapping
- missing zone 只能保持 missingness，不得在 M4 被提前解释成 red-like 执行结论

### M5 Final Gatekeeping Engine

- canonical owner: blocker / downgrade `decision_contract`
- 只负责实时 timing
- 不得输出新的 regime thesis
- 不得反向改写 `regime_state`
- blocker / downgrade / informational signals 必须分层

### M6 Execution Risk Ticket

- canonical owner: admission `admission_contract`
- 只生成最终可执行但不自动下单的票据
- 不得延长已 exhausted 的 episode
- 若需要重新进入，只能基于新的 episode 重新出票
- `pending_approval` 若出现，必须表示 admissible-but-not-yet-fully-approved

### Workflow Approval Binding

- canonical owner: `WorkflowBindingContract`
- canonical states: `waiting_gate_approval / waiting_ticket_approval / ready_for_execution / rejected`
- Gate Approval 与 Ticket Approval 是仅有的默认 formal manual approval points
- workflow 只绑定 legality，不重写 M5 blocker policy 或 M6 admission policy

## 特征开关

- `enable_regime_layer`
- `enable_episode_reseed`
- `enable_contract_continuity_note`

## 回滚原则

- 以 PR 为最小回滚单元
- 关闭 `enable_regime_layer` 后，系统必须退回 v1 event-driven 路径
- 回滚不得破坏 audit trail

## 人工边界

- 默认 formal manual points 只有：
  - `Gate Approval`
  - `Ticket Approval`
- 不存在默认 production `manual fair_value_estimate` 输入点
- `fair_value_estimate` compatibility fallback 若保留，必须显式标记为 non-canonical
- `EventOverride` 只作为例外桥接路径保留，不是常规手工控制面
