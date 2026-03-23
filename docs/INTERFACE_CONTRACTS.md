# INTERFACE_CONTRACTS — Short EUR 系统

Status: `ready_v1_5`

## 全局约定

- 时间统一使用 `ISO-8601 UTC`
- 缺失值统一使用 `null`
- `EUR/USD` 统一解释为 `USD per EUR`
- `signal_object != execution_object`
- 来源标签允许值：`LSEG / IBKR / DERIVED / MANUAL_OVERRIDE`
- freshness 允许值：`fresh / stale / missing / derived`

## runtime naming mapping

- 文档旧名 `SignalSnapshot` -> runtime `LSEGResearchSnapshot`
- 文档旧名 `ExecutionSnapshot` -> runtime `IBKRExecutionSnapshot`
- 文档旧名 `DriverPack` -> runtime `EventDriverPack`
- 文档旧名 `EpisodeState` 输出对象 -> runtime `EpisodeSnapshot`
- 文档旧名 `WatchlistDecision` -> runtime `WatchlistItem`
- 文档旧名 `ResearchTicketDraft` -> runtime `ResearchRiskTemplate`
- 文档旧名 `GateDecision` -> runtime `GatekeepingDecision`

以上旧名若继续出现在文档或测试里，只表示 compatibility naming，不表示 canonical owner。

## 通用对象

### `DataProvenance`

- `source_tag`
- `timestamp`
- `freshness_flag`

### `ErrorState`

- `error_code`
- `error_message`
- `degraded_mode`
- `blocking`

### `EventOverride`

- 仅允许作为 live 模式下的事件桥接例外对象
- 字段固定为：
  - `enabled`
  - `event_name`
  - `event_time_utc`
  - `hours_to_event`
  - `event_bias`
  - `source_type = manual_bridge`
  - `reason_code`
  - `entered_by`
  - `entered_at`
  - `expires_at`

约束：

- 只能补 `event_*` 字段，不允许补 market data
- 必须结构化，不允许自由文本 thesis
- 必须进入 `override_log`
- 必须带 TTL，`expires_at` 过期后禁止继续生效

补充说明：

- `fair_value_estimate` 不属于 `EventOverride`
- `fair_value_estimate` 若保留，只能作为 compatibility fallback，不是默认 production path

## 核心输入对象

### `SignalSnapshot`

- `signal_object = EURUSD_spot`
- `signal_spot_eurusd`
- `eur_ois_3m / eur_ois_1y / usd_ois_3m / usd_ois_1y`
- `eu_2y / eu_10y / us_2y / us_10y`
- `eurusd_realized_vol`
- `eurusd_iv`
- `event_calendar`
- `provenance`
- `error_state`

约束：

- `signal_spot_eurusd` 必填
- OIS / curve 字段允许部分缺失，但不可全部缺失
- `eurusd_iv` 在 `live` 模式下为必填研究层字段
- `live` 模式下若 `eurusd_iv` 缺失，M0 必须输出 blocking 语义，不允许继续进入正常研究链路

### `ExecutionSnapshot`

- `execution_object = EUR_futures_front`
- `exec_symbol_front`
- `exec_bid / exec_ask / exec_last`
- `front_expiry`
- `days_to_expiry`
- `signal_exec_basis`
- `basis_deviation_flag`
- `realtime_bars`
- `provenance`
- `error_state`

约束：

- `exec_symbol_front` 必填
- `days_to_expiry` 缺失时不允许进入最终票据
- `exec_last` 缺失时可观察，不可出票

## 核心输出对象

### `CanonicalMarketContext`

- canonical module owner: `M0`
- canonical surface: `m0_contract`
- retained compatibility surfaces:
  - `signal_exec_basis`
  - `basis_deviation_flag`
  - `research_stale`
  - `execution_stale`
  - `snapshot_assembly_log`

约束：

- `m0_contract` 是 market context boundary 的 canonical truth
- compatibility fields 可继续被下游读取，但不得替代 `m0_contract` owner 语义

### `DriverPack / EventDriverPack`

- `eur_ois_slope`
- `usd_ois_slope`
- `ois_slope_diff`
- `eu_us_2y_spread`
- `eu_us_10y_spread`
- `eu_curve_slope`
- `us_curve_slope`
- `curve_confirmation_flag`
- `iv_complacency_flag`
- `front_end_policy_driver`
- `curve_confirmation_driver`
- `long_end_relative_growth_driver`
- `volatility_complacency_driver`
- `driver_snapshot_summary`
- `driver_strength_score`
- canonical surface: `evidence_contract`
- compatibility helper fields:
  - `front_end_alignment`
  - `curve_confirmation`
  - `euro_bearish_score`

约束：

- `live` 模式下不得把 `eurusd_iv` 缺失当成正常 degraded driver 路径
- `iv_complacency_flag` 不得在 live 缺失 IV 时继续按正常逻辑生成
- `driver_strength_score` 不得被当成 regime / episode owner

### `RegimeDecision`

- `regime_state`
- `regime_confidence`
- `regime_version_id`
- `regime_start_time`
- `regime_half_life_hint`
- `regime_break_conditions`
- `regime_refresh_reason`
- `regime_summary_auto`
- canonical surface: `decision_contract`
- compatibility presentation fields:
  - `regime_refresh_reason`
  - `regime_summary_auto`
  - `regime_change_log`

允许值：

- `short_eur_favorable`
- `neutral`
- `short_eur_invalid`

约束：

- `regime_state` 不等于可直接交易
- `regime_break_conditions` 不得包含空字符串
- `regime` 结果不得由 M5/M6 反向覆盖

### `EpisodeState / EpisodeSnapshot`

- `episode_state`
- `episode_status`
- `dominant_driver`
- `dominant_driver_confidence`
- `next_catalyst`
- `episode_version_id`
- `episode_expiry_hint`
- `state_transition_reason`
- `state_transition_log`
- `episode_parent_regime_id`
- `episode_reseed_eligible`
- `episode_reseed_reason`
- `override_applied`
- `transition_legal`
- `transition_rule_applied`
- `downstream_permission`
- `ticketable_state`
- compatibility alias surface:
  - `ThesisState`
  - `ThesisSnapshot`

允许值：

- `EPISODE_IDLE`
- `EVENT_SHOCK`
- `POLICY_REPRICING_START`
- `MISPRICING_WINDOW`
- `REPRICING_CONFIRMATION`
- `EPISODE_EXHAUSTED`
- `EPISODE_INVALIDATED`

约束：

- 没有 `episode_expiry_hint` 的输出无效
- `EPISODE_EXHAUSTED != regime invalid`
- exhausted 后若 `episode_reseed_eligible=true`，允许后续创建新的 `episode_version_id`

### `WatchlistDecision / WatchlistItem`

- `tactical_fair_value_proxy`
- `fair_value_proxy`
- `price_vs_signal_gap`
- `mispricing_score`
- `watchlist_status`
- `watchlist_time_decay`
- `regime_alignment_state`
- `episode_alignment_state`
- `window_generation_reason`
- `window_decay_reason`
- `window_reseed_flag`

约束：

- canonical valuation input 必须是 `tactical_fair_value_proxy`
- `tactical_fair_value_proxy` 必须显式区分 `derived / fallback / unavailable`
- `watchlist_status=high_priority` 时必须同时给出 `window_generation_reason`
- 低波动率只能增强，不得单独触发 `high_priority`
- watchlist 关闭不等于 `regime_state=short_eur_invalid`
- `fair_value_proxy` 若保留，只能作为 compatibility surface

### `ResearchTicketDraft / ResearchRiskTemplate`

- `execution_reference_zone`
- `research_entry_zone`
- `research_invalidation`
- `episode_invalidation`
- `regime_invalidation`
- `event_invalidation`
- `research_soft_target`
- `ticket_validity_window`
- `research_rr_estimate`

约束：

- canonical execution-reference surface 必须是 `execution_reference_zone`
- `execution_reference_zone` 必须显式区分 `derived / compatibility_mapped / missing / blocked`
- `live` 模式下不得因为 `eurusd_iv` 缺失而仅降级成 low-confidence draft
- 若 live IV 缺失，研究层应在 M0 阻断，M4 不应继续生成正常草案
- `research_entry_zone` 若保留，只能作为 compatibility mapping

### `GateDecision / GatekeepingDecision`

- `ta_signal`
- `price_action_signal`
- `overall_gate`
- `suggested_tier`
- `final_gate_note_auto`
- `live_vs_research_deviation`
- canonical surface: `decision_contract`
- compatibility retained fields:
  - `gate_downgrade_rule_result`
  - `event_proximity_rule_result`
  - `reasons`

约束：

- M5 只能做 timing
- M5 不得改写 `regime_state`
- blocker reasons 与 downgrade reasons 必须在 canonical contract 中分离

### `ExecutionRiskTicket`

- `execution_symbol`
- `parent_regime_id`
- `episode_version_id`
- `entry_zone_final`
- `hard_stop_final`
- `soft_target_final`
- `position_tier`
- `price_invalidation`
- `episode_invalidation`
- `regime_invalidation`
- `event_invalidation`
- `time_stop`
- `event_hold_rule`
- `pre_event_reduce_rule`
- `post_event_add_rule`
- `contract_continuity_note`
- `roll_attention_flag`
- `reentry_allowed_after_exhaustion`
- canonical surface: `admission_contract`

约束：

- `overall_gate=red` 时禁止出票
- 到期过近时必须阻断
- 不允许自动续票或自动 roll
- `pending_approval` 若出现，必须是 formalized admission outcome
- `execution_risk_ticket = null` 时不得推导 ticket-related approval legality

### `WorkflowResult / WorkflowBindingContract`

- canonical owner: workflow approval-state legality
- canonical surface: `workflow_contract`
- canonical states:
  - `waiting_gate_approval`
  - `waiting_ticket_approval`
  - `ready_for_execution`
  - `rejected`
- retained compatibility surfaces:
  - `status`
  - `gate_approval`
  - `ticket_approval`
  - `execution_risk_ticket.status`

约束：

- `gate_approval` 只能在 `waiting_gate_approval` 合法
- `ticket_approval` 只能在 `waiting_ticket_approval` 合法
- illegal action attempts 必须显式可见，不得静默容忍
