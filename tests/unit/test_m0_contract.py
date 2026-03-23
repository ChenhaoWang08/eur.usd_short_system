from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from short_eur_system import (
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.runtime_errors import WorkflowRuntimeError
from short_eur_system.serialization import to_serializable


def _sample_lseg(**overrides) -> LSEGResearchSnapshot:
    payload = {
        "as_of": datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        "eurusd_spot": 1.0820,
        "fair_value_estimate": 1.0685,
        "ecb_ois_3m_change_bp": -18.0,
        "fed_ois_3m_change_bp": 4.0,
        "ecb_ois_1y_change_bp": -22.0,
        "fed_ois_1y_change_bp": 2.0,
        "eu_2y_yield_bp": 185.0,
        "us_2y_yield_bp": 380.0,
        "eu_10y_yield_bp": 220.0,
        "us_10y_yield_bp": 395.0,
        "eurusd_realized_vol_pct": 7.2,
        "eurusd_implied_vol_pct": 8.6,
    }
    payload.update(overrides)
    return LSEGResearchSnapshot(**payload)


def _sample_ibkr(**overrides) -> IBKRExecutionSnapshot:
    payload = {
        "as_of": datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        "front_contract": "6EM6",
        "expiry": date(2026, 6, 15),
        "days_to_expiry": 92,
        "bid": 1.0830,
        "ask": 1.0831,
        "last": 1.0830,
        "bar_open": 1.0845,
        "bar_high": 1.0848,
        "bar_low": 1.0829,
        "bar_close": 1.0830,
        "session_vwap": 1.0838,
    }
    payload.update(overrides)
    return IBKRExecutionSnapshot(**payload)


def test_m0_contract_shape_includes_admission_freshness_blocker_and_provenance() -> None:
    context = DataAdapterLayer(WorkflowConfig()).run(_sample_lseg(), _sample_ibkr())

    assert context.m0_contract is not None
    assert context.m0_contract.contract_version == "m0.v1"
    assert context.m0_contract.admission_status == "eligible"
    assert context.m0_contract.admission_eligible is True
    assert context.m0_contract.blocker_status == "clear"
    assert context.m0_contract.blocker_code is None
    assert context.m0_contract.freshness_status == "fresh"
    assert context.m0_contract.provenance["research_source_tag"] == "LSEG"
    assert context.m0_contract.provenance["execution_source_tag"] == "IBKR"


def test_m0_contract_marks_research_freshness_as_stale_without_changing_old_flags() -> None:
    research = _sample_lseg(as_of=datetime(2026, 3, 15, 5, 0, tzinfo=timezone.utc))
    execution = _sample_ibkr(as_of=datetime(2026, 3, 15, 8, 0, 45, tzinfo=timezone.utc))
    context = DataAdapterLayer(WorkflowConfig()).run(
        research,
        execution,
        now=datetime(2026, 3, 15, 8, 1, tzinfo=timezone.utc),
    )

    assert context.research_stale is True
    assert context.execution_stale is False
    assert context.m0_contract is not None
    assert context.m0_contract.freshness_status == "research_stale"
    assert context.m0_contract.freshness_evidence["research_status"] == "stale"
    assert context.m0_contract.freshness_evidence["execution_status"] == "fresh"


def test_m0_blocker_serialization_contains_canonical_contract_surface() -> None:
    research = _sample_lseg(
        eurusd_implied_vol_pct=None,
        data_mode="live",
        fetch_log={"configured_eurusd_iv_ric": "EUR3MO="},
    )

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        DataAdapterLayer(WorkflowConfig()).run(research, _sample_ibkr())

    payload = exc_info.value.payload
    assert payload["field_name"] == "eurusd_implied_vol_pct"
    assert payload["m0_contract"]["admission_status"] == "blocked"
    assert payload["m0_contract"]["admission_eligible"] is False
    assert payload["m0_contract"]["blocker_status"] == "blocking"
    assert payload["m0_contract"]["blocker_code"] == "M0_REQUIRED_SIGNAL_FIELD_MISSING"
    assert payload["m0_contract"]["provenance"]["research_source_tag"] == "LSEG"
    assert payload["metadata_context"]["contract_version"] == "metadata.v1"
    assert payload["metadata_context"]["runtime_owner"] == "m0_data_adapter"
    assert exc_info.value.error_contract.source == "workspace"
    assert exc_info.value.error_contract.field_path == "eurusd_implied_vol_pct"
    assert exc_info.value.error_contract.fail_closed is True


def test_m0_provenance_is_serializable_and_snapshot_log_contains_contract_evidence() -> None:
    research = _sample_lseg(fetch_log={"adapter_name": "ReplayPayloadLoader", "mode": "replay"})
    execution = _sample_ibkr(fetch_log={"adapter_name": "ReplayPayloadLoader", "mode": "replay"})
    context = DataAdapterLayer(WorkflowConfig()).run(research, execution)
    serialized = to_serializable(context)

    assert serialized["m0_contract"]["provenance"]["research_fetch_log_present"] is True
    assert serialized["m0_contract"]["provenance"]["execution_fetch_log_present"] is True
    assert serialized["snapshot_assembly_log"]["m0_contract"]["contract_version"] == "m0.v1"
    assert serialized["snapshot_assembly_log"]["metadata_context_contract_version"] == "metadata.v1"


def test_m0_metadata_context_serialization_shape_and_layering() -> None:
    research = _sample_lseg(
        notes=("research_note_a",),
        fetch_log={
            "adapter_name": "ReplayPayloadLoader",
            "mode": "replay",
            "missing_fields": ["eurusd_implied_vol_pct"],
        },
    )
    execution = _sample_ibkr(
        notes=("execution_note_a",),
        fallback_applied=True,
        fallback_reason="bid_ask_last_missing",
        quote_reference_type="historical_bar_close",
        quote_quality_status="fallback_bar_close",
        execution_price_reference="historical_bar_close",
        fetch_log={
            "adapter_name": "ReplayPayloadLoader",
            "mode": "replay",
            "missing_fields": ["bid", "ask"],
        },
    )

    context = DataAdapterLayer(WorkflowConfig()).run(research, execution)
    serialized = to_serializable(context)
    metadata = serialized["metadata_context"]

    assert metadata["contract_version"] == "metadata.v1"
    assert metadata["serialization_shape"] == "metadata_context.v1"
    assert metadata["runtime_owner"] == "m0_data_adapter"
    assert metadata["observability_owner"] == "engine_structured_logs"
    assert metadata["fetch_logs"]["research_fetch_log"]["adapter_name"] == "ReplayPayloadLoader"
    assert metadata["fetch_logs"]["execution_fetch_log"]["adapter_name"] == "ReplayPayloadLoader"
    assert metadata["snapshot_assembly_logs"]["m0_data_adapter"]["adapter_name"] == "M0 Data Adapter Layer"
    assert "research_missing_field:eurusd_implied_vol_pct" in metadata["provider_warnings"]
    assert "execution_missing_field:bid" in metadata["provider_warnings"]
    assert metadata["fallback_annotations"][0]["annotation_type"] == "execution_quote_fallback"
    assert metadata["fallback_annotations"][0]["policy_classification"] == "allowed_canonical_replay_reference"
    assert metadata["fallback_annotations"][0]["canonical_execution_reference_allowed"] is True
    assert "execution_quote_fallback_canonical_replay_exception" in metadata["provider_warnings"]
    assert "research_note_a" in metadata["provider_notes"]
    assert "execution_note_a" in metadata["provider_notes"]
    assert "event_name" not in serialized["research_market_snapshot"]
    assert "fair_value_estimate" not in serialized["research_market_snapshot"]
    assert serialized["valuation_context"]["fair_value_estimate"] == 1.0685


def test_m0_bridge_posture_freeze_markers_cover_required_surfaces() -> None:
    context = DataAdapterLayer(WorkflowConfig()).run(_sample_lseg(), _sample_ibkr())
    assert context.metadata_context is not None
    posture = context.metadata_context.bridge_posture
    required_surfaces = {
        "valuation_context",
        "research_snapshot",
        "execution_snapshot",
        "m0_contract",
        "basis_deviation_flag",
        "research_stale",
        "execution_stale",
        "signal_exec_basis",
        "snapshot_assembly_log",
    }
    assert required_surfaces.issubset(posture.keys())
    assert posture["valuation_context"]["classification"] == "sidecar"
    assert posture["valuation_context"]["direct_consumer_reads_allowed"] is False
    assert posture["snapshot_assembly_log"]["classification"] == "metadata_only"
    assert posture["valuation_context"]["future_cutover_pr"] == "PR-7_remove_valuation_context"
    assert all(surface["new_direct_reads_forbidden"] is True for surface in posture.values())


def test_m0_compatibility_path_keeps_existing_fields_for_downstream_consumers() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    driver_pack = EventDriverPackEngine(config).run(context)

    assert isinstance(context.signal_exec_basis, float)
    assert isinstance(context.basis_deviation_flag, bool)
    assert isinstance(context.research_stale, bool)
    assert isinstance(context.execution_stale, bool)
    assert context.snapshot_assembly_log is not None
    assert driver_pack.driver_snapshot_summary


def test_m0_research_market_snapshot_excludes_event_and_fair_value_and_uses_sidecars() -> None:
    context = DataAdapterLayer(WorkflowConfig()).run(_sample_lseg(), _sample_ibkr())
    serialized = to_serializable(context)

    assert hasattr(context.research_market_snapshot, "eurusd_spot")
    assert not hasattr(context.research_market_snapshot, "event_name")
    assert not hasattr(context.research_market_snapshot, "fair_value_estimate")
    assert context.valuation_context is not None
    assert context.valuation_context.fair_value_estimate == 1.0685
    assert context.valuation_context.compatibility_only is True
    assert "event_name" not in serialized["research_market_snapshot"]
    assert "fair_value_estimate" not in serialized["research_market_snapshot"]
    assert serialized["valuation_context"]["fair_value_estimate"] == 1.0685


def test_m0_same_day_expiry_is_no_longer_default_eligible() -> None:
    execution = _sample_ibkr(
        front_contract="6EH6",
        expiry=date(2026, 3, 15),
        days_to_expiry=0,
    )

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        DataAdapterLayer(WorkflowConfig()).run(_sample_lseg(), execution)

    payload = exc_info.value.payload
    assert exc_info.value.error_code == "M0_EXECUTION_CONTRACT_STATUS_BLOCKING"
    assert payload["selected_contract"] == "6EH6"
    assert payload["days_to_expiry"] == 0
    assert payload["execution_contract_status"] == "expired_or_same_day_expiry"
    assert payload["roll_rule_applied"] == "same_day_or_expired_contract_block"
    assert payload["m0_contract"]["admission_status"] == "blocked"
    assert payload["m0_contract"]["admission_eligible"] is False


def test_m0_structures_execution_quote_fallback_without_relying_on_notes() -> None:
    execution = _sample_ibkr(
        bid=1.0830,
        ask=1.0830,
        last=1.0830,
        live_quote_available=False,
        bid_ask_snapshot_available=False,
        quote_reference_type="historical_bar_close",
        quote_quality_status="fallback_bar_close",
        fallback_applied=True,
        fallback_reason="bid_ask_last_missing",
        execution_price_reference="historical_bar_close",
    )

    context = DataAdapterLayer(WorkflowConfig()).run(_sample_lseg(), execution)
    serialized = to_serializable(context)

    assert context.execution_market_snapshot.fallback_applied is True
    assert context.execution_market_snapshot.quote_reference_type == "historical_bar_close"
    assert context.execution_market_snapshot.quote_quality_status == "fallback_bar_close"
    assert context.execution_market_snapshot.execution_price_reference == "historical_bar_close"
    assert serialized["execution_market_snapshot"]["fallback_reason"] == "bid_ask_last_missing"
    assert serialized["snapshot_assembly_log"]["execution_market_snapshot"]["fallback_applied"] is True
    assert context.m0_contract is not None
    assert context.m0_contract.admission_status == "eligible"
    assert context.m0_contract.provenance["quote_fallback_policy_classification"] == "allowed_canonical_replay_reference"
    assert context.m0_contract.provenance["quote_fallback_canonical_execution_allowed"] is True


def test_m0_live_quote_fallback_is_fatal_and_aborts_at_m0() -> None:
    execution = _sample_ibkr(
        data_mode="live",
        fallback_applied=True,
        fallback_reason="bid_missing",
        quote_reference_type="partial_live_quote",
        quote_quality_status="partial_live_quote",
        execution_price_reference="synthetic_from_partial_live_quote",
    )
    research = _sample_lseg(data_mode="live")

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        DataAdapterLayer(WorkflowConfig()).run(research, execution)

    assert exc_info.value.error_code == "M0_QUOTE_FALLBACK_POLICY_BLOCKING"
    assert exc_info.value.payload["aborted_at_m0"] is True
    assert exc_info.value.payload["policy_classification"] == "fatal_untrusted_live_fallback"
    assert exc_info.value.payload["canonical_execution_reference_allowed"] is False


def test_engine_surfaces_aborted_at_m0_for_live_quote_fallback_fatal_path() -> None:
    execution = _sample_ibkr(
        data_mode="live",
        fallback_applied=True,
        fallback_reason="ask_missing",
        quote_reference_type="partial_live_quote",
        quote_quality_status="partial_live_quote",
        execution_price_reference="synthetic_from_partial_live_quote",
    )
    research = _sample_lseg(data_mode="live")

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        ShortEurWorkflowEngine(WorkflowConfig()).run(research, execution)

    assert exc_info.value.error_code == "M0_QUOTE_FALLBACK_POLICY_BLOCKING"
    assert exc_info.value.payload["aborted_at_m0"] is True


def test_m0_replay_partial_quote_fallback_is_degraded_metadata_only() -> None:
    execution = _sample_ibkr(
        fallback_applied=True,
        fallback_reason="bid_missing",
        quote_reference_type="partial_live_quote",
        quote_quality_status="partial_live_quote",
        execution_price_reference="synthetic_from_partial_live_quote",
    )
    context = DataAdapterLayer(WorkflowConfig()).run(_sample_lseg(), execution)

    assert context.m0_contract is not None
    assert context.m0_contract.admission_status == "degraded"
    assert context.m0_contract.blocker_status == "degraded"
    assert context.m0_contract.blocker_code == "M0_QUOTE_FALLBACK_METADATA_ONLY"
    assert context.m0_contract.provenance["quote_fallback_policy_classification"] == "degraded_metadata_only"
    assert context.m0_contract.provenance["quote_fallback_canonical_execution_allowed"] is False
    assert context.metadata_context is not None
    assert "execution_quote_fallback_metadata_only" in context.metadata_context.provider_warnings


def test_m0_contract_is_replay_visible_in_workflow_output() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)

    assert serialized["market_context"]["m0_contract"]["admission_status"] == "eligible"
    assert serialized["stage_snapshots"]["M0 Data Adapter Layer"]["m0_contract"]["contract_version"] == "m0.v1"
    assert "event_name" not in serialized["market_context"]["research_market_snapshot"]
    assert "fair_value_estimate" not in serialized["market_context"]["research_market_snapshot"]
