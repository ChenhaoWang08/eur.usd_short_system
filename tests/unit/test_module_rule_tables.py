from __future__ import annotations

from datetime import date, datetime, timezone

from short_eur_system import (
    GateColor,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    SuggestedTier,
    ThesisState,
    WatchlistStatus,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.m2_thesis_state_machine import ThesisStateMachine
from short_eur_system.m3_mispricing_watchlist import MispricingWatchlistEngine
from short_eur_system.m4_research_risk_template import ResearchRiskTemplateEngine
from short_eur_system.m5_final_gatekeeping import FinalGatekeepingEngine
from short_eur_system.m6_execution_risk_ticket import ExecutionRiskTicketEngine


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
        event_name="ECB repricing after dovish CPI surprise",
        hours_to_event=18.0,
        event_bias=-0.75,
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


def test_m2_transitions_positive_case_into_mispricing_window() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    driver_pack = EventDriverPackEngine(config).run(context)
    thesis = ThesisStateMachine(config).run(
        context,
        driver_pack,
        previous_state=ThesisState.REPRICING_START,
    )

    assert thesis.thesis_state == ThesisState.MISPRICING_WINDOW
    assert thesis.thesis_status.value == "confirm"
    assert thesis.dominant_driver == "front_end_policy_driver"


def test_m3_rule_table_marks_positive_case_high_priority() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    driver_pack = EventDriverPackEngine(config).run(context)
    thesis = ThesisStateMachine(config).run(context, driver_pack)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, thesis)

    assert watchlist.watchlist_status == WatchlistStatus.HIGH_PRIORITY
    assert watchlist.alignment_state.value == "aligned"
    assert watchlist.divergence_state.value == "large"


def test_m5_rule_table_downgrades_near_event_to_amber_starter() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    driver_pack = EventDriverPackEngine(config).run(context)
    thesis = ThesisStateMachine(config).run(context, driver_pack)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, thesis)
    research_ticket = ResearchRiskTemplateEngine(config).run(context, watchlist, thesis)
    gate = FinalGatekeepingEngine(config).run(context, thesis, watchlist, research_ticket)

    assert gate.overall_gate == GateColor.AMBER
    assert gate.suggested_tier == SuggestedTier.STARTER
    assert gate.event_proximity_state.value == "near"


def test_m6_builds_ticket_with_ordered_entry_band() -> None:
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    driver_pack = EventDriverPackEngine(config).run(context)
    thesis = ThesisStateMachine(config).run(context, driver_pack)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, thesis)
    research_ticket = ResearchRiskTemplateEngine(config).run(context, watchlist, thesis)
    gate = FinalGatekeepingEngine(config).run(context, thesis, watchlist, research_ticket)
    ticket = ExecutionRiskTicketEngine(config).run(
        context,
        thesis,
        gate,
        SuggestedTier.STARTER,
        research_ticket,
    )

    assert ticket.position_tier == SuggestedTier.STARTER
    assert ticket.entry_zone_final["low"] <= ticket.entry_zone_final["high"]
    assert "Section 5 - Event Handling" in ticket.trade_ticket_final
