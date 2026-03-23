# [V1.5][M0][PR-6A] Event Removal Regression Readout

## Validation targets
1. `CanonicalMarketContext` no longer exposes `event_context`.
2. M1/M1.5/M2/M4/M5 no longer direct-read event surfaces.
3. Runtime outputs no longer include event-derived canonical fields.
4. Stage2 valuation and Stage3 decision chain still run.
5. Acceptance replay remains operational after event removal.

## Test execution
- Command: `pytest -q tests/unit/test_m0_contract.py tests/unit/test_v1_5_observability.py tests/replay/test_acceptance_replays.py`
  - Result: `23 passed`
- Command: `pytest -q`
  - Result: `125 passed`

## Observed regressions and disposition
- Expected gate behavior changed on positive path (event downgrade removed):
  - `manual_review_starter` may now become `manual_gate_ready`
  - Tests updated to reflect event-free policy.

## Rollback readiness
Event removal is isolated to contract + consumer + observability surfaces. Rollback can be done by restoring:
- domain event fields and `event_context`
- M0 `_build_event_context` path
- M1–M6 event consumer reads
- engine event override structured logging stage

No data migration is required for rollback.
