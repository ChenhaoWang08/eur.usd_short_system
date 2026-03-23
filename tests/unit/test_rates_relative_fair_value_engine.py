from __future__ import annotations

from datetime import date, datetime, timezone

from short_eur_system import IBKRExecutionSnapshot, LSEGResearchSnapshot, WorkflowConfig
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.rates_relative_fair_value import RatesRelativeFairValueEngine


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


def _build_context(research_snapshot: LSEGResearchSnapshot):
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(research_snapshot, _sample_ibkr())
    return config, context


def test_rrfv_engine_derives_replay_sample_features_and_fair_value() -> None:
    config, context = _build_context(_sample_lseg())

    output = RatesRelativeFairValueEngine(config).run(context)

    assert output.contract_version == "valuation.v1"
    assert output.fallback_applied is False
    assert output.availability_status == "derived"
    assert output.feature_snapshot == {
        "x1_ois_curve_diff_bp": -2.0,
        "x2_2y_spread_bp": -195.0,
        "x3_10y_spread_bp": -175.0,
    }
    assert output.fair_value_estimate == 1.06725
    assert round(output.mispricing_gap, 5) == 0.01475
    assert round(output.mispricing_zscore, 6) == 3.757012
    assert output.mispricing_state == "rich_large"
    assert output.model_version == config.rrfv_model_version


def test_rrfv_engine_uses_manual_scalar_only_as_explicit_fallback() -> None:
    config, context = _build_context(
        _sample_lseg(
            fair_value_estimate=0.95,
            ecb_ois_1y_change_bp=None,
        )
    )

    output = RatesRelativeFairValueEngine(config).run(context)

    assert output.fallback_applied is True
    assert output.availability_status == "fallback"
    assert output.fair_value_estimate == 0.95
    assert output.fallback_reason == "required_inputs_missing:ecb_ois_1y_change_bp"
    assert output.source_reference == "research_snapshot.fair_value_estimate"


def test_rrfv_engine_surfaces_unavailable_when_no_mainline_inputs_or_fallback_exist() -> None:
    config, context = _build_context(
        _sample_lseg(
            fair_value_estimate=None,
            ecb_ois_1y_change_bp=None,
        )
    )

    output = RatesRelativeFairValueEngine(config).run(context)

    assert output.fallback_applied is True
    assert output.availability_status == "unavailable"
    assert output.fair_value_estimate is None
    assert output.mispricing_state == "unavailable"
    assert output.source_reference == "valuation_output.unavailable"


def test_rrfv_engine_keeps_manual_input_only_as_compatibility_sidecar_fallback() -> None:
    config, context = _build_context(
        _sample_lseg(
            fair_value_estimate=0.95,
            ecb_ois_1y_change_bp=None,
            fetch_log={
                "adapter_name": "LsegWorkspaceAdapter",
                "manual_inputs": {"fair_value_estimate": 0.95},
            },
        )
    )

    output = RatesRelativeFairValueEngine(config).run(context)

    assert output.fallback_applied is True
    assert output.availability_status == "fallback"
    assert output.source_reference == "research_snapshot.fetch_log.manual_inputs.fair_value_estimate"
    assert output.provenance["fallback_source_type"] == "manual_input"
