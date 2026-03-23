# [V1.5][M0][PR-6A] Event Output Cleanup Readout

## Canonical output contract cleanup

### Removed fields
- `EventDriverPack.event_name`
- `EventDriverPack.event_window_active`
- `EpisodeSnapshot.next_catalyst`
- `ResearchRiskTemplate.event_invalidation`
- `ResearchRiskTemplate.event_risk_note`
- `GatekeepingDecision.event_proximity_rule_result`
- `GatekeepingDecision.event_proximity_state`
- `ExecutionRiskTicket.event_invalidation`
- `ExecutionRiskTicket.event_hold_rule`
- `ExecutionRiskTicket.pre_event_reduce_rule`
- `ExecutionRiskTicket.post_event_add_rule`
- `ExecutionRiskTicket.event_proximity_state`

### Replacement / adjusted fields
- `ResearchRiskTemplate.template_context_note` replaces event-only note text.
- M5 gate summary and note text now reference regime/episode/deviation/expiry only.
- M6 trade ticket keeps Instrument/Entry/Risk/Reward/Continuity sections without event handling section.

## Structured output cleanup
- Removed `event_override_bridge_log` stage type and payload generation.
- M0 structured payload no longer emits event override trace fields.

## Compatibility posture
No event compatibility bridge is retained in active output contracts.
