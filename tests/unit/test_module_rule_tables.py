from __future__ import annotations

from datetime import date, datetime, timezone

from short_eur_system import (
    EpisodeState,
    GateColor,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    RegimeState,
    SuggestedTier,
    WatchlistStatus,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_5_regime_layer import RegimeLayerEngine
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.m2_thesis_state_machine import EpisodeStateMachine
from short_eur_system.m3_mispricing_watchlist import MispricingWatchlistEngine
from short_eur_system.m4_research_risk_template import ResearchRiskTemplateEngine
from short_eur_system.m5_final_gatekeeping import FinalGatekeepingEngine
from short_eur_system.m6_execution_risk_ticket import ExecutionRiskTicketEngine
from short_eur_system.rates_relative_fair_value import RatesRelativeFairValueEngine


def _sample_lseg() -> LSEGResearchSnapshot:
    return LSEGResearchSnapshot(
        as_of=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        eurusd_spot=1.0820,
        fair_value_estimate=1.0685,
        ecb_ois_3m_change_bp=-18.0,
        fed_ois_3m_change_bp=4.0,
        ecb_ois_1y_change_bp=-22.0,
        fed_ois_1y_change_bp=2.0,
        eu_2y_yield_bp=185.0,
        us_2y_yield_bp=380.0,
        eu_10y_yield_bp=220.0,
        us_10y_yield_bp=395.0,
        eurusd_realized_vol_pct=7.2,
        eurusd_implied_vol_pct=8.6,
    )


def _sample_ibkr() -> IBKRExecutionSnapshot:
    return IBKRExecutionSnapshot(
        as_of=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        front_contract="6EM6",
        expiry=date(2026, 6, 15),
        days_to_expiry=92,
        bid=1.0830,
        ask=1.0831,
        last=1.0830,
        bar_open=1.0845,
        bar_high=1.0848,
        bar_low=1.0829,
        bar_close=1.0830,
        session_vwap=1.0838,
    )


def _build_chain():
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    return config, context, valuation_output, driver_pack, regime


def test_m1_5_marks_positive_case_as_favorable_regime() -> None:
    _, _, _, _, regime = _build_chain()

    assert regime.regime_state == RegimeState.SHORT_EUR_FAVORABLE
    assert regime.regime_confidence is not None


def test_m2_transitions_positive_case_into_mispricing_window() -> None:
    config, context, valuation_output, driver_pack, regime = _build_chain()
    episode = EpisodeStateMachine(config).run(
        context,
        driver_pack,
        regime,
        valuation_output,
        previous_state=EpisodeState.POLICY_REPRICING_START,
    )

    assert episode.episode_state == EpisodeState.MISPRICING_WINDOW
    assert episode.episode_status.value == "confirm"
    assert episode.dominant_driver == "front_end_policy_driver"


def test_m3_rule_table_marks_positive_case_high_priority() -> None:
    config, context, valuation_output, driver_pack, regime = _build_chain()
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)

    assert watchlist.watchlist_status == WatchlistStatus.HIGH_PRIORITY
    assert watchlist.regime_alignment_state.value == "aligned"
    assert watchlist.episode_alignment_state.value == "aligned"
    assert watchlist.divergence_state.value == "large"


def test_m2_and_m3_support_episode_reseed_under_same_regime() -> None:
    config, context, valuation_output, driver_pack, regime = _build_chain()
    episode = EpisodeStateMachine(config).run(
        context,
        driver_pack,
        regime,
        valuation_output,
        previous_state=EpisodeState.EPISODE_EXHAUSTED,
    )
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)

    assert episode.episode_reseed_eligible is True
    assert watchlist.window_reseed_flag is True


def test_m5_rule_table_without_event_proximity_can_produce_green_half() -> None:
    config, context, valuation_output, driver_pack, regime = _build_chain()
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)
    research_ticket = ResearchRiskTemplateEngine(config).run(context, watchlist, regime, episode, valuation_output)
    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, research_ticket, valuation_output)

    assert gate.overall_gate == GateColor.GREEN
    assert gate.suggested_tier == SuggestedTier.HALF


def test_m6_builds_ticket_with_regime_and_episode_ids() -> None:
    config, context, valuation_output, driver_pack, regime = _build_chain()
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)
    research_ticket = ResearchRiskTemplateEngine(config).run(context, watchlist, regime, episode, valuation_output)
    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, research_ticket, valuation_output)
    ticket = ExecutionRiskTicketEngine(config).run(
        context,
        regime,
        episode,
        gate,
        SuggestedTier.STARTER,
        research_ticket,
    )

    assert ticket.position_tier == SuggestedTier.STARTER
    assert ticket.entry_zone_final["low"] <= ticket.entry_zone_final["high"]
    assert ticket.parent_regime_id == regime.regime_version_id
    assert ticket.episode_version_id == episode.episode_version_id
    assert "Section 5 - Continuity" in ticket.trade_ticket_final
