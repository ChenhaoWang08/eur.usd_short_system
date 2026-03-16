# SSOT v1.5

Status: `ready_v1_5`

## 顶层定义

Short EUR 系统不再把整套流程定义为单轮 `event-driven thesis`，而是升级为：

- 上层：`RegimeDecision`
- 中层：`EpisodeState`
- 下层：mispricing / gate / ticket

系统仍保持以下边界不变：

- 单一策略：`Short EUR`
- 单一研究对象：`EUR/USD spot + OIS + EU/US rates`
- 单一执行对象：`EUR futures front contract`
- 双数据层：`LSEG delayed research` 与 `IBKR realtime execution`
- 双审批点：`Gate Approval` 与 `Ticket Approval`
- 不自动下单
- 强制保留 `signal_object != execution_object`

## 核心对象

- `SignalSnapshot`
- `ExecutionSnapshot`
- `DriverPack`
- `RegimeDecision`
- `EpisodeState`
- `WatchlistDecision`
- `ResearchTicketDraft`
- `GateDecision`
- `ExecutionRiskTicket`

## 模块定义

### M1 Driver Pack

- 结构化 OIS、spread、curve、vol driver
- 不直接输出交易结论

### M1.5 Regime Layer

- 输出 `short_eur_favorable / neutral / short_eur_invalid`
- 只能由研究层数据驱动
- 不得被 M5/M6 的实时价格反向覆盖

### M2 Episode State Machine

- 只表达当前 regime 下的一次可交易窗口
- 不是长期环境判断器
- 允许 `EPISODE_EXHAUSTED` 后在同一 regime 下合法 reseed

### M3 Mispricing & Watchlist Engine

- 量化 regime-aware 的错价窗口
- 允许同一 regime 下多次重新开窗
- 低波动率只能增强窗口，不得替代主驱动

### M4 Research Risk Template

- 只负责研究层预交易票
- 必须区分 `research / episode / regime / event` 失效逻辑

### M5 Final Gatekeeping Engine

- 只负责实时 timing
- 不得输出新的 regime thesis
- 不得反向改写 `regime_state`

### M6 Execution Risk Ticket

- 只生成最终可执行但不自动下单的票据
- 不得延长已 exhausted 的 episode
- 若需要重新进入，只能基于新的 episode 重新出票

## 特征开关

- `enable_regime_layer`
- `enable_episode_reseed`
- `enable_contract_continuity_note`

## 回滚原则

- 以 PR 为最小回滚单元
- 关闭 `enable_regime_layer` 后，系统必须退回 v1 event-driven 路径
- 回滚不得破坏 audit trail
