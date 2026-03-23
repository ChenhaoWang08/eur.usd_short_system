# PR-5 Metadata Context Contract Readout

## Goal
在不做 full consumer cutover 的前提下，建立 `metadata_context` runtime contract，并完成 M0 最小 wiring。

## Runtime Contract
`metadata_context` 定义于 `short_eur_system/domain.py::MetadataContext`。

### Shape
- `contract_version: str`
- `serialization_shape: str`
- `runtime_owner: str`
- `observability_owner: str`
- `provider_diagnostics: dict[str, Any]`
- `provider_warnings: tuple[str, ...]`
- `provider_notes: tuple[str, ...]`
- `fetch_logs: dict[str, Any]`
- `snapshot_assembly_logs: dict[str, Any]`
- `fallback_annotations: tuple[dict[str, Any], ...]`
- `source_debug_payloads: dict[str, Any]`
- `migrated_legacy_surfaces: tuple[str, ...]`
- `bridge_posture: dict[str, dict[str, Any]]`

### Serialization shape
当前固定为：
- `contract_version = "metadata.v1"`
- `serialization_shape = "metadata_context.v1"`

并通过 `to_serializable(...)` 进入：
- workflow output `market_context.metadata_context`
- M0 error payload（blocking 场景）
- stage snapshots（通过 `market_context` 透出）

## Ownership
- runtime owner: `m0_data_adapter`
- observability owner: `engine_structured_logs`

## Migrated Legacy Surfaces
本 PR 从旧 surface 迁入 `metadata_context` 的主内容：
- `research_snapshot.notes`
- `execution_snapshot.notes`
- `research_snapshot.fetch_log`
- `execution_snapshot.fetch_log`
- `research_snapshot.override_log`
- `execution_snapshot.fallback_reason`
- `snapshot_assembly_log`

## Minimal Wiring Implemented
- `CanonicalMarketContext` 新增 `metadata_context` 字段。
- M0 在 success 与 blocking 路径都组装 `metadata_context`。
- M0 assembly log 增加 `metadata_context_contract_version`。
- Engine structured log M0 payload 新增：
  - `metadata_context_contract_version`
  - `metadata_context_present`
  - metadata warning/fallback 计数
- override structured log 新增 metadata contract version 与 metadata compatibility surface 标记。

## Out of Scope (kept intentionally)
- 未做 M1–M6 全量 consumer 改路。
- 未删除 `event_context`/`valuation_context`/`research_snapshot`/`execution_snapshot`/`m0_contract`。
- 未改 quote fallback final policy。

## Patch Evidence
- `short_eur_system/domain.py`
- `short_eur_system/m0_data_adapter.py`
- `short_eur_system/engine.py`
- `tests/unit/test_m0_contract.py`
- `tests/unit/test_v1_5_observability.py`
