from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone

from short_eur_system import (
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    WatchlistStatus,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_5_regime_layer import RegimeLayerEngine
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.m2_thesis_state_machine import EpisodeStateMachine
from short_eur_system.m3_mispricing_watchlist import MispricingWatchlistEngine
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


def _build_chain(research_snapshot: LSEGResearchSnapshot):
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(research_snapshot, _sample_ibkr())
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    return config, context, valuation_output, driver_pack, regime, episode


def test_m3_canonical_proxy_contract_is_present_on_standard_path() -> None:
    config, context, valuation_output, driver_pack, regime, episode = _build_chain(_sample_lseg())

    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)

    assert watchlist.tactical_fair_value_proxy is not None
    assert watchlist.tactical_fair_value_proxy.contract_version == "m3.v1"
    assert watchlist.tactical_fair_value_proxy.valuation_mode == "rates_relative_mainline"
    assert watchlist.tactical_fair_value_proxy.availability_status == "derived"
    assert watchlist.tactical_fair_value_proxy.fallback_triggered is False
    assert watchlist.tactical_fair_value_proxy.source_reference == "valuation_output.fair_value_estimate"
    assert watchlist.fair_value_proxy == watchlist.tactical_fair_value_proxy.proxy_value
    assert watchlist.price_vs_signal_gap == (
        context.research_snapshot.eurusd_spot - watchlist.tactical_fair_value_proxy.proxy_value
    )


def test_m3_marks_live_manual_scalar_as_legacy_fallback_only_when_mainline_inputs_are_missing() -> None:
    research = _sample_lseg(
        data_mode="live",
        fair_value_estimate=0.95,
        fetch_log={
            "adapter_name": "LsegWorkspaceAdapter",
            "manual_inputs": {"fair_value_estimate": 0.95},
        },
    )
    config, context, valuation_output, driver_pack, regime, episode = _build_chain(research)
    fallback_valuation_output = replace(
        valuation_output,
        fair_value_estimate=0.95,
        fair_value_band_low=0.946,
        fair_value_band_high=0.954,
        mispricing_gap=context.research_snapshot.eurusd_spot - 0.95,
        mispricing_zscore=10.0,
        mispricing_state="rich_large",
        fallback_applied=True,
        fallback_reason="required_inputs_missing:ecb_ois_1y_change_bp",
        availability_status="fallback",
        source_reference="research_snapshot.fair_value_estimate",
    )

    watchlist = MispricingWatchlistEngine(config).run(
        context,
        driver_pack,
        regime,
        episode,
        fallback_valuation_output,
    )

    assert watchlist.tactical_fair_value_proxy is not None
    assert watchlist.tactical_fair_value_proxy.valuation_mode == "legacy_manual_fallback"
    assert watchlist.tactical_fair_value_proxy.availability_status == "fallback"
    assert watchlist.tactical_fair_value_proxy.fallback_triggered is True
    assert watchlist.fair_value_proxy == 0.95
    assert "FallbackTriggered=true" in watchlist.watchlist_note_auto
    assert any("Legacy manual fair_value_estimate fallback" in reason for reason in watchlist.reasons)


def test_m3_prefers_rates_relative_mainline_over_live_manual_scalar_when_inputs_are_available() -> None:
    research = _sample_lseg(
        data_mode="live",
        fair_value_estimate=0.95,
        fetch_log={
            "adapter_name": "LsegWorkspaceAdapter",
            "manual_inputs": {"fair_value_estimate": 0.95},
        },
    )
    config, context, valuation_output, driver_pack, regime, episode = _build_chain(research)

    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)

    assert watchlist.tactical_fair_value_proxy is not None
    assert watchlist.tactical_fair_value_proxy.valuation_mode == "rates_relative_mainline"
    assert watchlist.tactical_fair_value_proxy.availability_status == "derived"
    assert watchlist.tactical_fair_value_proxy.fallback_triggered is False
    assert watchlist.fair_value_proxy == valuation_output.fair_value_estimate
    assert watchlist.fair_value_proxy != 0.95


def test_m3_unavailable_proxy_is_separated_from_fallback_and_forces_watchlist_off() -> None:
    config, context, valuation_output, driver_pack, regime, episode = _build_chain(_sample_lseg())
    unavailable_valuation_output = replace(
        valuation_output,
        fair_value_estimate=None,
        fair_value_band_low=None,
        fair_value_band_high=None,
        mispricing_gap=None,
        mispricing_zscore=None,
        mispricing_state="unavailable",
        availability_status="unavailable",
    )

    watchlist = MispricingWatchlistEngine(config).run(
        context,
        driver_pack,
        regime,
        episode,
        unavailable_valuation_output,
    )

    assert watchlist.tactical_fair_value_proxy is not None
    assert watchlist.tactical_fair_value_proxy.valuation_mode == "unavailable"
    assert watchlist.tactical_fair_value_proxy.availability_status == "unavailable"
    assert watchlist.tactical_fair_value_proxy.proxy_value is None
    assert watchlist.watchlist_status == WatchlistStatus.OFF
    assert watchlist.mispricing_score == 0.0
    assert watchlist.fair_value_proxy == context.research_snapshot.eurusd_spot
    assert watchlist.price_vs_signal_gap == 0.0
    assert watchlist.entry_reference_zone_research is None


def test_m3_proxy_contract_marks_stale_research_freshness() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(
        _sample_lseg(as_of=datetime(2026, 3, 15, 5, 0, tzinfo=timezone.utc)),
        _sample_ibkr(as_of=datetime(2026, 3, 15, 8, 0, 45, tzinfo=timezone.utc)),
        now=datetime(2026, 3, 15, 8, 1, tzinfo=timezone.utc),
    )
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)

    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)

    assert watchlist.tactical_fair_value_proxy is not None
    assert watchlist.tactical_fair_value_proxy.freshness_status == "stale"


def test_m3_tactical_proxy_is_replay_visible_in_workflow_output() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)

    assert serialized["watchlist_item"]["tactical_fair_value_proxy"]["contract_version"] == "m3.v1"
    assert (
        serialized["stage_snapshots"]["M3 Mispricing & Watchlist Engine"]["tactical_fair_value_proxy"][
            "availability_status"
        ]
        == "derived"
    )
