# [V1.5][M0][PR-6A] Event Removal Inventory Readout

## Scope
PR-6A executes owner decision: event is removed from the active runtime chain.

## Inventory Summary

### 1. Runtime objects that previously carried event fields
- `CanonicalMarketContext.event_context` (removed)
- `EventContext` dataclass (removed)
- `EventDriverPack.event_name`, `EventDriverPack.event_window_active` (removed)
- `EpisodeSnapshot.next_catalyst` (removed)
- `ResearchRiskTemplate.event_invalidation`, `ResearchRiskTemplate.event_risk_note` (removed)
- `GatekeepingDecision.event_proximity_rule_result`, `GatekeepingDecision.event_proximity_state` (removed)
- `ExecutionRiskTicket.event_invalidation`, `event_hold_rule`, `pre_event_reduce_rule`, `post_event_add_rule`, `event_proximity_state` (removed)
- `EventProximityState`, `EventOverrideReasonCode`, `EventOverride` (removed from active domain exports)

### 2. Direct event consumers that were cut
- `m0_data_adapter.py`: `_build_event_context()` and all event-sidecar wiring
- `m1_event_driver.py`: event_context read + event-window derivation
- `m1_5_regime_layer.py`: event bias input and event conflict flag
- `m2_thesis_state_machine.py`: event bias/event window inference and catalyst output
- `m4_research_risk_template.py`: event invalidation/event note generation
- `m5_final_gatekeeping.py`: event proximity blockers/downgrades/annotations
- `m6_execution_risk_ticket.py`: event admission checks and event handling template sections
- `engine.py`: event override bridge stage logging

### 3. Runtime outputs that previously exposed event-derived fields
Removed from canonical runtime outputs and stage snapshots:
- `event_window_active`
- `next_catalyst`
- `event_invalidation`
- `event_proximity_*`
- `event_near` / `event_too_close` downgrade or blocker reasons
- event override audit stage (`event_override_bridge_log`)

### 4. Docs / tests / artifacts with historical event references
- Historical replay fixtures still contain legacy `event_*` input keys.
- Event-focused docs/readouts are retained as historical evidence and no longer define active behavior.

## Final inventory conclusion
Event is no longer an active runtime dependency. Legacy event material remains historical-only and is not consumed by the live decision chain.
