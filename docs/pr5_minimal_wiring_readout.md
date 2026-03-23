# PR-5 Minimal Wiring Readout

## Final Changed File List

### Runtime patch
- `short_eur_system/domain.py`
- `short_eur_system/m0_data_adapter.py`
- `short_eur_system/engine.py`
- `short_eur_system/__init__.py`

### Tests
- `tests/unit/test_m0_contract.py`
- `tests/unit/test_v1_5_observability.py`

### Readouts
- `docs/pr5_metadata_inventory_readout.md`
- `docs/pr5_metadata_context_contract_readout.md`
- `docs/pr5_bridge_posture_freeze_readout.md`
- `docs/pr5_direct_consumer_risk_map.md`
- `docs/pr5_minimal_wiring_readout.md`

## What Landed
- M0 domain contract 增加 `metadata_context`。
- M0 assembly 阶段构建 `metadata_context`，并在 blocking/success 路径都落地。
- `metadata_context` 含 diagnostics/warnings/notes/fetch logs/assembly logs/fallback annotations/debug payloads。
- bridge posture freeze marker 以 runtime 数据结构形式固定 (`metadata_context.bridge_posture`)。
- engine structured logs 对 metadata 采用 `metadata_context` 优先读取，旧路径保留 fallback。
- override structured log 兼容 surface 增加 `metadata_context.fallback_annotations` 标记。

## What Stayed Unchanged (Intentional)
- 未做 M1–M6 full consumer cutover。
- 未删除旧 wide surfaces。
- 未修改 decision / gate / ticketability 主链决策逻辑。
- 未处理 quote fallback final policy。

## Compatibility Markers Added
- `m0_data_adapter._bridge_posture()` 中冻结以下对象：
  - `event_context`
  - `valuation_context`
  - `research_snapshot`
  - `execution_snapshot`
  - `m0_contract`
  - `basis_deviation_flag`
  - `research_stale`
  - `execution_stale`
  - `signal_exec_basis`
  - `snapshot_assembly_log`

## Test Coverage Added/Updated
1. `metadata_context` serialization shape
- `test_m0_metadata_context_serialization_shape_and_layering`

2. canonical facts 与 metadata 分层存在性
- `test_m0_metadata_context_serialization_shape_and_layering`

3. observability 优先从 `metadata_context` 取 metadata
- `test_m0_observability_payload_prioritizes_metadata_context_source_trace`
- `test_structured_logs_cover_v1_5_canonical_surfaces_on_positive_run`
- `test_structured_logs_capture_event_override_audit_and_remain_serializable`

4. bridge posture 标记一致性
- `test_m0_bridge_posture_freeze_markers_cover_required_surfaces`

## Test Run Evidence
- `pytest -q tests/unit/test_m0_contract.py tests/unit/test_v1_5_observability.py tests/replay/test_acceptance_replays.py` -> `23 passed`
- `pytest -q tests/unit/test_structured_logging.py tests/unit/test_rates_relative_fair_value_engine.py tests/unit/test_m6_admission_contract.py` -> `12 passed`
