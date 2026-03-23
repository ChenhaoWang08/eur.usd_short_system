from __future__ import annotations

from datetime import date, datetime, timezone

from short_eur_system import (
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_event_driver import EventDriverPackEngine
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


def _build_driver_pack(
    *,
    research_snapshot: LSEGResearchSnapshot | None = None,
    execution_snapshot: IBKRExecutionSnapshot | None = None,
    now: datetime | None = None,
):
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(
        research_snapshot or _sample_lseg(),
        execution_snapshot or _sample_ibkr(),
        now=now,
    )
    return EventDriverPackEngine(config).run(context)


def test_m1_contract_shape_exposes_canonical_evidence_surface() -> None:
    driver_pack = _build_driver_pack()

    assert driver_pack.evidence_contract is not None
    assert driver_pack.evidence_contract.contract_version == "m1.v1"
    assert driver_pack.evidence_contract.layer_role == "driver_evidence_layer"
    assert driver_pack.evidence_contract.conclusion_ownership == "regime_episode_workflow_not_owned"
    assert driver_pack.evidence_contract.aggregate_evidence_strength == driver_pack.driver_strength_score


def test_m1_evidence_surface_marks_legacy_conclusion_leakage_without_removing_helpers() -> None:
    driver_pack = _build_driver_pack()

    assert driver_pack.evidence_contract is not None
    assert driver_pack.evidence_contract.legacy_semantic_leakage_fields == (
        "driver_strength_score",
        "front_end_alignment",
        "curve_confirmation",
        "euro_bearish_score",
    )
    assert driver_pack.front_end_alignment is True
    assert driver_pack.curve_confirmation is True
    assert driver_pack.euro_bearish_score == driver_pack.driver_strength_score


def test_m1_reasons_are_evidence_oriented_not_thesis_owning() -> None:
    driver_pack = _build_driver_pack()
    combined = " ".join(driver_pack.reasons).lower()

    assert "thesis" not in combined
    assert "evidence" in combined
    assert "evidence_strength" in driver_pack.driver_snapshot_summary


def test_m1_replay_missing_iv_marks_uncertainty_without_blocking() -> None:
    research = _sample_lseg(eurusd_implied_vol_pct=None, data_mode="replay")
    driver_pack = _build_driver_pack(research_snapshot=research)

    assert driver_pack.volatility_complacency_driver == 0.5
    assert driver_pack.evidence_contract is not None
    assert "iv_missing_replay_neutralized" in driver_pack.evidence_contract.uncertainty_flags
    assert "iv_complacency_flag" not in driver_pack.evidence_contract.support_signals


def test_m1_stale_research_is_visible_as_uncertainty() -> None:
    research = _sample_lseg(as_of=datetime(2026, 3, 15, 4, 0, tzinfo=timezone.utc))
    execution = _sample_ibkr(as_of=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc))
    driver_pack = _build_driver_pack(
        research_snapshot=research,
        execution_snapshot=execution,
        now=datetime(2026, 3, 15, 8, 5, tzinfo=timezone.utc),
    )

    assert driver_pack.evidence_contract is not None
    assert "research_stale" in driver_pack.evidence_contract.uncertainty_flags


def test_m1_evidence_contract_is_serializable_and_replay_visible() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)

    assert serialized["event_driver_pack"]["evidence_contract"]["contract_version"] == "m1.v1"
    assert serialized["stage_snapshots"]["M1 Driver Pack"]["evidence_contract"]["layer_role"] == (
        "driver_evidence_layer"
    )
