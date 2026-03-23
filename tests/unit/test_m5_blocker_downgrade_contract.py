from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone

from short_eur_system import (
    GateColor,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_5_regime_layer import RegimeLayerEngine
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.m2_thesis_state_machine import EpisodeStateMachine
from short_eur_system.m3_mispricing_watchlist import MispricingWatchlistEngine
from short_eur_system.m4_research_risk_template import ResearchRiskTemplateEngine
from short_eur_system.m5_final_gatekeeping import FinalGatekeepingEngine
from short_eur_system.rates_relative_fair_value import RatesRelativeFairValueEngine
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


def _build_chain(*, research_snapshot: LSEGResearchSnapshot | None = None, execution_snapshot: IBKRExecutionSnapshot | None = None):
    config = WorkflowConfig()
    research = _sample_lseg() if research_snapshot is None else research_snapshot
    execution = _sample_ibkr() if execution_snapshot is None else execution_snapshot
    context = DataAdapterLayer(config).run(research, execution)
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)
    draft = ResearchRiskTemplateEngine(config).run(context, watchlist, regime, episode, valuation_output)
    return config, context, valuation_output, driver_pack, regime, episode, watchlist, draft


def test_m5_contract_shape_and_downgrade_separation_on_positive_path() -> None:
    config, context, valuation_output, _, regime, episode, watchlist, draft = _build_chain()

    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, draft, valuation_output)

    assert gate.decision_contract is not None
    assert gate.decision_contract.contract_version == "m5.v1"
    assert gate.decision_contract.blocker_reasons == ()
    assert gate.decision_contract.downgrade_reasons == ()
    assert gate.decision_contract.final_gate == GateColor.GREEN
    assert gate.decision_contract.deviation_measure_status == "measured"
    assert gate.decision_contract.approval_recommendation == "manual_gate_ready"
    assert gate.decision_contract.gate_summary is not None


def test_m5_hard_blocker_precedence_overrides_downgrade_reasons() -> None:
    near_expiry_execution = _sample_ibkr(front_contract="6EH6", expiry=date(2026, 3, 16), days_to_expiry=1)
    config, context, valuation_output, _, regime, episode, watchlist, draft = _build_chain(execution_snapshot=near_expiry_execution)

    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, draft, valuation_output)

    assert gate.overall_gate == GateColor.RED
    assert gate.decision_contract is not None
    assert gate.decision_contract.blocker_reasons == ("contract_too_close",)
    assert gate.decision_contract.downgrade_reasons == ()
    assert "hard_blockers_override=red/none" in gate.decision_contract.precedence_trace


def test_m5_large_deviation_is_explicit_blocker_not_downgrade() -> None:
    far_execution = _sample_ibkr(
        bid=1.0890,
        ask=1.0892,
        last=1.0891,
        bar_open=1.0900,
        bar_high=1.0904,
        bar_low=1.0888,
        bar_close=1.0891,
        session_vwap=1.0897,
    )
    config, context, valuation_output, _, regime, episode, watchlist, draft = _build_chain(execution_snapshot=far_execution)

    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, draft, valuation_output)

    assert gate.overall_gate == GateColor.RED
    assert gate.decision_contract is not None
    assert "large_deviation" in gate.decision_contract.blocker_reasons
    assert "large_deviation" not in gate.decision_contract.downgrade_reasons


def test_m5_missing_zone_stays_explicit_and_does_not_serialize_inf_deviation() -> None:
    config, context, valuation_output, _, regime, episode, watchlist, _ = _build_chain()
    missing_zone_watchlist = replace(watchlist, entry_reference_zone_research=None)
    missing_zone_draft = ResearchRiskTemplateEngine(config).run(
        context,
        missing_zone_watchlist,
        regime,
        episode,
        valuation_output,
    )

    gate = FinalGatekeepingEngine(config).run(
        context,
        regime,
        episode,
        missing_zone_watchlist,
        missing_zone_draft,
        valuation_output,
    )

    assert gate.decision_contract is not None
    assert gate.decision_contract.deviation_measure_status == "missing"
    assert "risk_template_incomplete" in gate.decision_contract.blocker_reasons
    assert "research_zone_missing" in gate.decision_contract.blocker_reasons
    assert gate.live_vs_research_deviation is None
    assert "live_vs_research_deviation=unavailable" in gate.reasons[0]


def test_m5_malformed_execution_last_is_explicit_blocker_and_anomaly() -> None:
    config, context, valuation_output, _, regime, episode, watchlist, draft = _build_chain()
    malformed_context = replace(
        context,
        execution_snapshot=replace(context.execution_snapshot, last=float("nan")),
    )

    gate = FinalGatekeepingEngine(config).run(
        malformed_context,
        regime,
        episode,
        watchlist,
        draft,
        valuation_output,
    )

    assert gate.overall_gate == GateColor.RED
    assert gate.decision_contract is not None
    assert "malformed_exec_last" in gate.decision_contract.blocker_reasons
    assert "execution_last_non_finite" in gate.decision_contract.anomaly_flags
    assert gate.live_vs_research_deviation is None


def test_m5_decision_contract_is_replay_visible_in_workflow_output() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)

    assert serialized["gatekeeping_decision"]["decision_contract"]["contract_version"] == "m5.v1"
    assert serialized["stage_snapshots"]["M5 Final Gatekeeping Engine"]["decision_contract"]["downgrade_reasons"] == []


def test_m5_blocks_non_canonical_execution_reference_under_quote_fallback_policy() -> None:
    fallback_execution = _sample_ibkr(
        fallback_applied=True,
        fallback_reason="bid_missing",
        quote_reference_type="partial_live_quote",
        quote_quality_status="partial_live_quote",
        execution_price_reference="synthetic_from_partial_live_quote",
    )
    config, context, valuation_output, _, regime, episode, watchlist, draft = _build_chain(
        execution_snapshot=fallback_execution
    )

    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, draft, valuation_output)

    assert gate.decision_contract is not None
    assert "execution_reference_not_canonical" in gate.decision_contract.blocker_reasons
    assert gate.overall_gate == GateColor.RED
