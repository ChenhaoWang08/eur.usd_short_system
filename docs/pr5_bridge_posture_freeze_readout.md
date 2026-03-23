# PR-5 Bridge Posture Freeze Readout

## Goal
冻结 PR-5 期间的 bridge posture，明确哪些 surface 只是桥接，不是 canonical decision input。

## Freeze Source of Truth
runtime freeze marker 固化在：
- `short_eur_system/m0_data_adapter.py::_bridge_posture()`
- 通过 `market_context.metadata_context.bridge_posture` 暴露

## Frozen Surfaces

| Surface | Classification | Temporary direct read allowed | New direct reads forbidden | Planned cutover PR |
|---|---|---:|---:|---|
| `event_context` | sidecar | yes | yes | PR-6A |
| `valuation_context` | sidecar | yes | yes | PR-6B |
| `research_snapshot` | compatibility_alias | yes | yes | PR-6A + PR-6B |
| `execution_snapshot` | compatibility_alias | yes | yes | PR-6B |
| `m0_contract` | compatibility_alias | yes | yes | PR-6A + PR-6B |
| `basis_deviation_flag` | compatibility_alias | yes | yes | PR-6B |
| `research_stale` | compatibility_alias | yes | yes | PR-6A + PR-6B |
| `execution_stale` | compatibility_alias | yes | yes | PR-6B |
| `signal_exec_basis` | compatibility_alias | yes | yes | PR-6B |
| `snapshot_assembly_log` | metadata_only (observability scope) | yes (observability only) | yes | PR-6A + PR-6B |

## Canonical Core (unchanged)
- `research_market_snapshot`
- `execution_market_snapshot`
- `integrity_contract`

## Policy Notes
- `event_context` 明确是 metadata/sidecar，不再定义为 canonical decision input。
- `valuation_context` 明确是 sidecar/compatibility bridge，本 PR 保留 `RatesRelativeFairValueEngine` 过渡期读取。
- `research_snapshot` / `execution_snapshot` / `m0_contract` 仅作为 compatibility alias surface 保留。

## Test Evidence
- `tests/unit/test_m0_contract.py::test_m0_bridge_posture_freeze_markers_cover_required_surfaces`
