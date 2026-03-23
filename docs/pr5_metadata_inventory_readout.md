# PR-5 Metadata Inventory Readout

## Scope
本读数只覆盖 PR-5 范围：
- metadata inventory
- metadata_context contract landing
- bridge posture freeze
- direct consumer 风险识别

不包含 full consumer cutover，也不包含 quote fallback final policy。

## Inventory Summary

### Canonical facts (current canonical core)
- `research_market_snapshot.*`
- `execution_market_snapshot.*`
- `integrity_contract.*`

### Metadata only (quarantine target)
- `research_snapshot.notes`
- `execution_snapshot.notes`
- `research_snapshot.fetch_log`
- `execution_snapshot.fetch_log`
- `snapshot_assembly_log`
- fallback annotations (`execution_snapshot.fallback_*`, event override logs)
- raw provenance detail (`m0_contract.provenance` full payload, observability-only)

### Sidecar surfaces
- `event_context` (metadata/sidecar bridge)
- `valuation_context` (sidecar/compatibility bridge)

### Compatibility alias surfaces
- `research_snapshot` (alias to `research_market_snapshot`)
- `execution_snapshot` (alias to `execution_market_snapshot`)
- `m0_contract` (alias to `integrity_contract`)
- `signal_exec_basis`
- `basis_deviation_flag`
- `research_stale`
- `execution_stale`

## Field-Level Classification (M0 context)

### Canonical facts
- `research_market_snapshot`: canonical
- `execution_market_snapshot`: canonical
- `integrity_contract`: canonical

### Metadata only
- `metadata_context.provider_diagnostics`: metadata
- `metadata_context.provider_warnings`: metadata
- `metadata_context.provider_notes`: metadata
- `metadata_context.fetch_logs`: metadata
- `metadata_context.snapshot_assembly_logs`: metadata
- `metadata_context.fallback_annotations`: metadata
- `metadata_context.source_debug_payloads`: metadata
- `metadata_context.migrated_legacy_surfaces`: metadata
- `metadata_context.bridge_posture`: metadata (freeze marker)

### Sidecar
- `event_context.*`: sidecar
- `valuation_context.*`: sidecar

### Compatibility alias
- `research_snapshot`: compatibility alias
- `execution_snapshot`: compatibility alias
- `m0_contract`: compatibility alias
- `signal_exec_basis`: compatibility alias
- `basis_deviation_flag`: compatibility alias
- `research_stale`: compatibility alias
- `execution_stale`: compatibility alias
- `snapshot_assembly_log`: retained compatibility/observability alias

## Direct Consumer Usage Snapshot

### Uses canonical
- `RatesRelativeFairValueEngine`: `research_market_snapshot`

### Uses sidecar
- `RatesRelativeFairValueEngine`: `valuation_context`
- `M1`: `event_context`
- `M1.5`: `event_context`, `valuation_context`
- `M2`: `event_context`, `valuation_context`
- `M4`: `event_context`, `valuation_context`
- `M5`: `event_context`

### Uses compatibility aliases
- `M1/M1.5/M2/M3/M4`: `research_snapshot`
- `M3`: `m0_contract`, `basis_deviation_flag`, `research_stale`
- `M5`: `execution_snapshot`, `basis_deviation_flag`, `execution_stale`
- `M6`: `execution_snapshot`, `signal_exec_basis`
- `engine structured logs`: `m0_contract` (兼容读取)、`research_snapshot`、`execution_snapshot`
- `feishu notifier`: `basis_deviation_flag`, `research_stale`, `execution_stale`

## Patch Evidence
- `short_eur_system/domain.py`
- `short_eur_system/m0_data_adapter.py`
- `short_eur_system/engine.py`
