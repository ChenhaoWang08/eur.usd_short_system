# ENGINEERING_PLAYBOOK — Short EUR 系统

Status: `ready_v1_5`

## 总原则

- 单一策略、单一方向、单一执行对象
- 先契约，后实现
- 先小步，后集成
- 先可审计，后可优化
- 默认自动运行，人工只保留 `Gate Approval` 与 `Ticket Approval`

## 开发顺序

### Phase 0

- 文档冻结
- repo skeleton
- logging / test skeleton

### Phase 1

- 类型系统与字段契约
- 核心对象：
  - `SignalSnapshot`
  - `ExecutionSnapshot`
  - `DriverPack`
  - `RegimeDecision`
  - `EpisodeState`
  - `WatchlistDecision`
  - `ResearchTicketDraft`
  - `GateDecision`
  - `ExecutionRiskTicket`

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

- `M1.5` 只能由研究层数据驱动
- `M2` 只表达当前 regime 下的一次 episode
- `M3` 允许同一 regime 下多次开窗，但必须有新的 `window_generation_reason`
- `M5` 只负责 timing，不得生成新的 regime thesis
- `M6` 不得自动续票，不得自动 roll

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

### 边界

- 当前模块只做自己的事
- 没有把研究层逻辑带进执行层
- 没有把执行层逻辑反带回 regime

### 测试

- 单元测试通过
- 相关集成测试通过
- 相关 replay 样例通过
- 阻断 / 降级路径被覆盖

### 日志

- 新逻辑有结构化日志
- 错误有码
- override 有日志
- 无静默失败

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

- `regime_change_log`
- `episode_state_transition_log`
- `episode_reseed_log`
- `watchlist_change_log`
- `research_ticket_log`
- `gate_decision_log`
- `ticket_generation_log`
- `contract_roll_attention_log`
- `override_log`
