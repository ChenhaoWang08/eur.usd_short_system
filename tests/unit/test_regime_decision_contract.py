from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone

from short_eur_system import (
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_5_regime_layer import RegimeLayerEngine
from short_eur_system.m1_event_driver import EventDriverPackEngine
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


def _build_regime_decision(
    *,
    research_snapshot: LSEGResearchSnapshot | None = None,
    execution_snapshot: IBKRExecutionSnapshot | None = None,
):
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(
        research_snapshot or _sample_lseg(),
        execution_snapshot or _sample_ibkr(),
    )
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    return RegimeLayerEngine(config).run(context, driver_pack, valuation_output)


def test_regime_decision_contract_shape_exposes_canonical_surface() -> None:
    regime = _build_regime_decision()

    assert regime.decision_contract is not None
    assert regime.decision_contract.contract_version == "m1_5.v1"
    assert regime.decision_contract.decision_owner == "m1_5_regime_layer"
    assert regime.decision_contract.decision_state == regime.regime_state
    assert regime.decision_contract.provenance["execution_not_used"] is True


def test_regime_decision_contract_is_deterministically_serializable() -> None:
    regime_one = _build_regime_decision()
    regime_two = _build_regime_decision()

    assert to_serializable(regime_one.decision_contract) == to_serializable(regime_two.decision_contract)


def test_regime_decision_marks_upstream_uncertainty_as_insufficiency() -> None:
    research = _sample_lseg(eurusd_implied_vol_pct=None, data_mode="replay")
    regime = _build_regime_decision(research_snapshot=research)

    assert regime.decision_contract is not None
    assert "m1:iv_missing_replay_neutralized" in regime.decision_contract.insufficiency_flags


def test_regime_decision_marks_component_dispersion_and_neutral_band() -> None:
    research = _sample_lseg(
        eu_2y_yield_bp=330.0,
        us_2y_yield_bp=380.0,
        eu_10y_yield_bp=410.0,
        us_10y_yield_bp=395.0,
    )
    regime = _build_regime_decision(research_snapshot=research)

    assert regime.decision_contract is not None
    assert "component_score_dispersion" in regime.decision_contract.conflict_flags
    assert "neutral_regime_band" in regime.decision_contract.ambiguity_flags


def test_regime_decision_compatibility_surface_stays_intact() -> None:
    regime = _build_regime_decision()

    assert regime.regime_state == regime.state
    assert regime.regime_confidence is not None
    assert regime.regime_summary_auto
    assert regime.regime_refresh_reason
    assert regime.regime_change_log


def test_regime_decision_contract_is_replay_visible() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)

    assert serialized["regime_decision"]["decision_contract"]["contract_version"] == "m1_5.v1"
    assert serialized["stage_snapshots"]["M1.5 Regime Layer"]["decision_contract"]["decision_owner"] == (
        "m1_5_regime_layer"
    )


def test_regime_decision_uses_canonical_valuation_output_instead_of_valuation_context_sidecar() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    baseline = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    assert context.valuation_context is not None
    remapped_context = replace(
        context,
        valuation_context=replace(
            context.valuation_context,
            fair_value_estimate=0.95,
            source_type="manual_input",
        ),
    )
    remapped = RegimeLayerEngine(config).run(remapped_context, driver_pack, valuation_output)

    assert baseline.decision_contract is not None
    assert remapped.decision_contract is not None
    assert baseline.decision_contract.evidence_inputs["price_gap"] == remapped.decision_contract.evidence_inputs["price_gap"]
    assert baseline.decision_contract.evidence_trace["valuation_input_mode"] == "valuation_output.derived"
    assert remapped.decision_contract.evidence_trace["valuation_input_mode"] == "valuation_output.derived"
