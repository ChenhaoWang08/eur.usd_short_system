# Stage 3 Decision Boundary Spec

## Goal

Stage 3 将 Stage 2 的 valuation output 接入决策主链，形成四段式 canonical decision surface：

1. `setup qualification output`（M3）
2. `risk template output`（M4）
3. `gate output`（M5）
4. `ticketability output`（M6）

workflow 继续只拥有 approval-state legality，不重新拥有 valuation / setup / gate policy。

## Implemented Boundary

当前实现代码路径：

- [m3_mispricing_watchlist.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m3_mispricing_watchlist.py)
- [m4_research_risk_template.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m4_research_risk_template.py)
- [m5_final_gatekeeping.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m5_final_gatekeeping.py)
- [m6_execution_risk_ticket.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/m6_execution_risk_ticket.py)
- [engine.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/engine.py)

新增 canonical sub-surfaces：

- `SetupQualificationContract`
- `RiskTemplateContract`
- `GateDecisionContract` additive Stage 3 fields
- `TicketabilityContract`

## Upstream Inputs

Stage 3 只消费以下上游主链：

- `valuation_output`
- `regime_decision`
- `episode_snapshot`
- `market_context`
- `execution_snapshot`

禁止重新读取：

- `manual fair_value_estimate` 作为主路径
- event 占位默认值作为主决策依据

## M3 Boundary

M3 仍保留 `WatchlistItem` compatibility surface，但 canonical owner 已收口到：

- `watchlist_item.setup_contract`

当前最小输出字段：

- `setup_state`
- `watchlist_state`
- `setup_tier`
- `qualification_reason`
- `qualification_blockers`
- `qualification_downgrades`
- `mispricing_significance`
- `valuation_alignment`
- `entry_readiness_state`
- `setup_regime_state`
- `setup_regime_confidence`
- `regime_valuation_alignment_state`
- `alignment_reason`
- `alignment_blocker`
- `alignment_downgrade`

## M4 Boundary

M4 仍保留 `ResearchRiskTemplate` compatibility surface，但 canonical owner 已收口到：

- `research_risk_template.risk_template_contract`

当前最小输出字段：

- `entry_reference_zone`
- `invalidation_rule`
- `target_reference`
- `expected_reversion_path`
- `validity_window`
- `risk_reward_estimate`
- `template_quality_state`
- `template_missing_fields`

## M5 Boundary

M5 继续使用 `GateDecisionContract`，但已扩展为 Stage 3 gate owner。  
新增最小字段：

- `approval_recommendation`
- `gate_confidence`
- `gate_summary`

M5 显式消费：

- valuation significance
- regime/valuation alignment
- setup state
- template quality
- fallback/degraded status

## M6 Boundary

M6 保留 `admission_contract` 作为 compatibility / upstream legality layer，同时新增：

- `execution_risk_ticket.ticketability_contract`

最小字段：

- `draftable_state`
- `ticketable_state`
- `draft_blockers`
- `ticket_blockers`
- `ticket_payload`
- `approval_handoff_state`

## Workflow Boundary

workflow 不改状态机，只接收 M6 handoff 结果。  
当前最小清晰链路：

- `gate approve` -> ticket generated with `ticketability_contract`
- `approval_handoff_state = waiting_ticket_approval`
- workflow state -> `waiting_ticket_approval`

## Compatibility

保留但降级为 compatibility surface：

- `watchlist_status`
- `entry_reference_zone_research`
- `research_entry_zone`
- `trade_ticket_final`
- `admission_contract`

## Evidence

运行证据：

- [post_stage3_replay_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_replay_output.json)
- [post_stage3_gate_approved_output.json](/Users/chenhaowang/Desktop/futsthuil/artifacts/stage3/post_stage3_gate_approved_output.json)

## Rollback

如需回滚 Stage 3：

1. 回滚 M3 setup contract 改动
2. 回滚 M4 risk template contract 改动
3. 回滚 M5 Stage 3 gate additive fields
4. 回滚 M6 ticketability contract 改动
5. 保留 Stage 2 valuation mainline
