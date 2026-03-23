# PR-1 Structured Error Contract Foundation Readout

## Scope
This PR lands only the structured error foundation and keeps current behavior unchanged:
- additive `error_contract` companion on `WorkflowRuntimeError`
- stable runtime error-code registry (including reserved codes for PR-2/PR-3/PR-4)
- stable serialization shape (`error_contract.v1`)
- structured logging alignment (keep legacy payload path; add top-level mirror for machine parsing)

Out of scope in this PR:
- no workspace fatal-policy tightening
- no IBKR fatal-policy tightening
- no M0 engine abort policy
- no M3/M4/M5/M6 rewrite
- no full metadata quarantine cutover

## Files Changed
- [runtime_errors.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/runtime_errors.py)
- [structured_logging.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/structured_logging.py)
- [__main__.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/__main__.py)
- [test_runtime_errors.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_runtime_errors.py)
- [test_structured_logging.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_structured_logging.py)

## Before / After Contract Diff
### Before
`WorkflowRuntimeError.as_payload()` (legacy surface):
```json
{
  "module_name": "M0 Data Adapter Layer",
  "source_tag": "LSEG",
  "error_code": "M0_REQUIRED_SIGNAL_FIELD_MISSING",
  "error_message": "Live research snapshot is missing required EUR/USD implied vol.",
  "blocking": true,
  "degraded_mode": false,
  "payload": {"field_name": "eurusd_implied_vol_pct"},
  "error_contract": {
    "source": "workspace",
    "severity": "fatal",
    "error_code": "M0_REQUIRED_SIGNAL_FIELD_MISSING",
    "field_path": "eurusd_implied_vol_pct",
    "message": "Live research snapshot is missing required EUR/USD implied vol.",
    "provider_detail": {"field_name": "eurusd_implied_vol_pct"},
    "fail_closed": true,
    "retryable": false,
    "observed_at": "2026-03-17T07:00:00+00:00"
  }
}
```

`runtime_error` structured log:
- `payload.error_contract` exists
- no top-level `error_contract`

### After
`WorkflowRuntimeError.as_payload()` still preserves all legacy keys and now uses a stable, versioned contract payload:
```json
{
  "module_name": "M0 Data Adapter Layer",
  "source_tag": "LSEG",
  "error_code": "M0_REQUIRED_SIGNAL_FIELD_MISSING",
  "error_message": "Live research snapshot is missing required EUR/USD implied vol.",
  "blocking": true,
  "degraded_mode": false,
  "payload": {"field_name": "eurusd_implied_vol_pct"},
  "error_contract": {
    "contract_version": "error_contract.v1",
    "source": "workspace",
    "severity": "fatal",
    "error_code": "M0_REQUIRED_SIGNAL_FIELD_MISSING",
    "stable_error_code": true,
    "field_path": "eurusd_implied_vol_pct",
    "message": "Live research snapshot is missing required EUR/USD implied vol.",
    "provider_detail": {"field_name": "eurusd_implied_vol_pct"},
    "fail_closed": true,
    "retryable": false,
    "observed_at": "2026-03-17T07:00:00+00:00"
  }
}
```

`runtime_error` structured log now contains both:
- compatibility bridge: `payload.error_contract`
- stable top-level mirror: `error_contract`

This keeps existing consumers working while giving new consumers a deterministic location.

## Stable Error-Code Registry (PR-1)
PR-1 introduces a stable registry in `runtime_errors.py`:
- function: `stable_runtime_error_codes()`
- function: `is_stable_runtime_error_code(error_code)`

Registry includes:
- currently active codes (`M0_*`, `LSEG_*`, etc.)
- reserved owner-approved codes for PR-2/PR-3/PR-4 (no behavior change yet), including:
  - `WORKSPACE_SPOT_MISSING`
  - `WORKSPACE_OIS_MISSING`
  - `WORKSPACE_YIELDS_MISSING`
  - `WORKSPACE_SCHEMA_INVALID`
  - `WORKSPACE_PROVIDER_INVALID_OBJECT`
  - `IBKR_CONTRACT_SELECTION_FAILURE`
  - `IBKR_EXPIRY_SAME_DAY`
  - `IBKR_EXPIRY_MISSING`
  - `IBKR_PROVIDER_SESSION_FAILURE`
  - `ENGINE_ABORT_AT_M0`

## Structured Logging Alignment
`StructuredLogEvent` adds optional `error_contract` top-level field.

For runtime errors in `__main__.py`:
- still emits legacy error context inside `payload`
- still emits `error_code` / `degraded_mode`
- now mirrors `error_contract` at top level using the same serialized shape

No non-error stage logs are behaviorally changed.

## Tests
Executed:
```bash
pytest -q tests/unit/test_runtime_errors.py tests/unit/test_structured_logging.py
pytest -q tests/unit/test_m0_contract.py tests/unit/test_lseg_adapter.py
```

Observed:
- `8 passed` for runtime/structured logging
- `16 passed` for impacted M0/LSEG regression checks

## Risks
- Dual-surface period (`payload.error_contract` + top-level `error_contract`) is intentional compatibility but requires consumer discipline.
- Registry is now explicit; any newly introduced code not registered will be marked `stable_error_code=false` until added.
- `provider_detail` remains payload-derived by default; wide payloads still flow through structured logs.

## Rollback
Rollback scope:
- [runtime_errors.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/runtime_errors.py)
- [structured_logging.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/structured_logging.py)
- [__main__.py](/Users/chenhaowang/Desktop/futsthuil/short_eur_system/__main__.py)
- [test_runtime_errors.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_runtime_errors.py)
- [test_structured_logging.py](/Users/chenhaowang/Desktop/futsthuil/tests/unit/test_structured_logging.py)

Suggested rollback command:
```bash
git restore short_eur_system/runtime_errors.py short_eur_system/structured_logging.py short_eur_system/__main__.py tests/unit/test_runtime_errors.py tests/unit/test_structured_logging.py docs/pr1_error_contract_readout.md
```

Rollback verification:
```bash
pytest -q tests/unit/test_runtime_errors.py tests/unit/test_structured_logging.py tests/unit/test_m0_contract.py tests/unit/test_lseg_adapter.py
```
