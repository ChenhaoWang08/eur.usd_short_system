# [V1.5][M0][PR-6A] Event Consumer Cut Readout

## M1 (`m1_event_driver.py`)
Removed:
- `context.event_context` reads
- `event_window_active` derivation
- event missing uncertainty flag
- event inputs from evidence contract payload

## M1.5 (`m1_5_regime_layer.py`)
Removed:
- research event bias input
- event-bias conflict flag (`event_bias_vs_rates_conflict`)
- event-window trace in evidence

## M2 (`m2_thesis_state_machine.py`)
Removed:
- event bias and event window inference branch
- catalyst output (`next_catalyst`)
- event-based invalidation text

## M4 (`m4_research_risk_template.py`)
Removed:
- event invalidation field generation
- event risk note text
Replaced with:
- `template_context_note` (non-event context summary)

## M5 (`m5_final_gatekeeping.py`)
Removed:
- event proximity state computation
- event-based blocker `event_too_close`
- event-based downgrade `event_near`
- event proximity annotations and summary fragments

## M6 (`m6_execution_risk_ticket.py`)
Removed:
- event-invalidation admission requirement
- event-window admission requirement
- event-based tier downgrade path
- event hold/reduce/add rule template fields

## Engine / observability
- Removed event override bridge stage and payload mapping from structured logging.

## Outcome
M1–M6 no longer directly read event surfaces and no longer emit event-derived decision outputs.
