# M0 Redesign Spec

## 目标

把 M0 从“混合 research + execution + event + fair value + notes 的宽边界”收缩为 Stage 1 所需的最小边界：

1. `research_market_snapshot`
2. `execution_market_snapshot`
3. `integrity_contract`

本 spec 只定义边界，不引入新的 fair value algorithm，也不改 M3-M6 业务语义。

## 新边界

### 1. `research_market_snapshot`

只保留 research-side market facts：

- `as_of`
- `source_tag`
- `data_mode`
- `eurusd_spot`
- `eu_2y_yield_bp`
- `us_2y_yield_bp`
- `eu_10y_yield_bp`
- `us_10y_yield_bp`
- `ecb_ois_3m_change_bp`
- `fed_ois_3m_change_bp`
- `ecb_ois_1y_change_bp`
- `fed_ois_1y_change_bp`
- `eurusd_realized_vol_pct`
- `eurusd_implied_vol_pct`
- `fetch_log`

### 2. `execution_market_snapshot`

只保留 execution-side market facts + contract identity + quote quality evidence：

- `as_of`
- `source_tag`
- `data_mode`
- `candidate_contracts`
- `contract_selection_mode`
- `selected_contract`
- `selected_contract_expiry`
- `days_to_expiry`
- `execution_contract_status`
- `roll_rule_applied`
- `bid`
- `ask`
- `last`
- `bar_open`
- `bar_high`
- `bar_low`
- `bar_close`
- `session_vwap`
- `live_quote_available`
- `bid_ask_snapshot_available`
- `quote_reference_type`
- `quote_quality_status`
- `fallback_applied`
- `fallback_reason`
- `execution_price_reference`
- `fetch_log`

### 3. `integrity_contract`

只保留 M0 boundary integrity / provenance / freshness / blocker：

- `contract_version`
- `required_live_sources`
- `source_availability`
- `admission_status`
- `admission_eligible`
- `blocker_status`
- `blocker_code`
- `blocker_reason`
- `blocker_payload`
- `freshness_status`
- `freshness_evidence`
- `provenance`
- `historical_fallback_allowed`
- `replay_allowed`

## M0 禁止再包含的内容

以下内容必须迁出 M0：

- event
  - `event_name`
  - `hours_to_event`
  - `event_bias`
  - `event_override`
  - `override_log`
- fair value
  - `fair_value_estimate`
- narrative
  - research-side narrative notes that are not pure market provenance
- downstream semantics
  - regime
  - episode
  - gate
  - workflow

## Deprecated 字段清单

以下字段在 Stage 1 后应视为 deprecated in M0 boundary：

- `research_snapshot.event_name`
- `research_snapshot.hours_to_event`
- `research_snapshot.event_bias`
- `research_snapshot.event_override`
- `research_snapshot.override_log`
- `research_snapshot.fair_value_estimate`
- `research_snapshot.notes` 中非纯 market provenance 的 narrative 文本

## Compatibility 说明

Stage 1 不直接重写 M3-M6，因此需要显式 compatibility posture：

- `CanonicalMarketContext` 可以在兼容期内继续暴露旧字段
- 但 canonical owner 改为：
  - `research_market_snapshot`
  - `execution_market_snapshot`
  - `integrity_contract`
- 旧字段若暂时保留，只能视为 compatibility bridge，不再是 canonical boundary truth

## 下游 breakage 风险

### Event removal risk

当前明确依赖 event 字段的模块：

- M1
- M1.5
- M2
- M4
- M5

所以 event 从 M0 移除后，必须同步给出 consumer map 与后续适配计划，不能静默删除。

### Fair value relocation risk

当前明确依赖 `fair_value_estimate` 的模块：

- M1.5
- M2
- M3
- M4

因此 Stage 1 只能先把 fair value 从 M0 边界语义上迁出，不能直接让消费链失联。

### Quote transparency risk

当前下游默认把 `bid/ask/last` 当真实 live quote 使用：

- M0
- M5
- M6

所以 quote fallback 必须先结构化可见，再谈更激进的 quote policy。

## Rollback 方案

如果 owner 不批准这份 redesign spec：

- 保持当前 `CanonicalMarketContext` 宽边界
- 不进入 Task 4-7 代码整改
- 将 Stage 1 停留在 forensic 证据阶段

如果 owner 批准后进入整改，再需要回滚：

- 恢复旧的 `LSEGResearchSnapshot -> CanonicalMarketContext` 注入路径
- 恢复旧的 event / fair value 宽边界字段
- 恢复旧的 quote fallback notes-only transparency

## Owner 审批要点

owner 需要明确批准以下收缩方向：

1. M0 只保留 market snapshot + integrity
2. event 从 M0 移除
3. fair value 不再属于 M0 边界
4. quote fallback 必须结构化透明
5. contract selection / roll guard 必须前移并可审计

## 本 spec 之后的允许动作

只有在 owner 审批通过后，才允许进入：

- Task 4 `Contract Selection / Roll Guard Fix`
- Task 5 `Quote Fallback Transparency Fix`
- Task 6 `Remove Event From M0`
- Task 7 `Fair Value Relocation Prep`

## 本 spec 之后的禁止动作

在 owner 审批前，禁止：

- 直接改 M0 代码
- 顺手重写 M3 / M4 / M5 / M6
- 为了“先能出单”修改 gate 或 workflow 逻辑

