from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import date, datetime
from enum import Enum
from typing import Any


_METADATA_KEYS = frozenset(
    {
        "admission_contract",
        "audit_trail",
        "availability_status",
        "basis_threshold",
        "bid_ask_snapshot_available",
        "bridge_posture",
        "candidate_contracts",
        "compatibility_only",
        "contract_selection_mode",
        "contract_version",
        "data_mode",
        "decision_contract",
        "derivation_mode",
        "derivation_note",
        "episode_parent_regime_id",
        "episode_version_id",
        "evidence_contract",
        "execution_latency_seconds",
        "execution_object",
        "execution_price_reference",
        "execution_snapshot",
        "execution_stale",
        "fallback_annotations",
        "fallback_applied",
        "fallback_reason",
        "fetch_log",
        "fetch_logs",
        "freshness_evidence",
        "freshness_status",
        "integrity_contract",
        "legacy_fields_retained",
        "legacy_mapping_applied",
        "live_quote_available",
        "m0_contract",
        "manual_gate_required",
        "metadata_context",
        "migrated_legacy_surfaces",
        "model_version",
        "notes",
        "observability_owner",
        "parent_regime_id",
        "provider_diagnostics",
        "provider_notes",
        "provider_warnings",
        "provenance",
        "quote_reference_type",
        "quote_quality_status",
        "regime_change_log",
        "regime_version_id",
        "research_latency_minutes",
        "research_snapshot",
        "research_stale",
        "risk_template_contract",
        "runtime_mode",
        "runtime_owner",
        "selected_contract",
        "selected_contract_expiry",
        "serialization_shape",
        "setup_contract",
        "signal_object",
        "snapshot_assembly_log",
        "snapshot_assembly_logs",
        "source_debug_payloads",
        "source_reference",
        "source_tag",
        "stage_snapshots",
        "state_transition_log",
        "structured_logs",
        "ticketability_contract",
        "valuation_context",
        "workflow_contract",
        "estimation_window",
    }
)


def to_serializable(value: Any) -> Any:
    if is_dataclass(value):
        return {
            field.name: to_serializable(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: to_serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_serializable(item) for item in value]
    return value


def to_operator_view(value: Any) -> Any:
    return _strip_metadata(to_serializable(value))


def _strip_metadata(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _strip_metadata(item)
            for key, item in value.items()
            if key not in _METADATA_KEYS
        }
    if isinstance(value, list):
        return [_strip_metadata(item) for item in value]
    return value
