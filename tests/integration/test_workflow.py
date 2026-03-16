from __future__ import annotations

from datetime import date, datetime, timezone

from short_eur_system import (
    EpisodeState,
    EventOverride,
    EventOverrideReasonCode,
    GateApproval,
    GateApprovalAction,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    RegimeState,
    ShortEurWorkflowEngine,
    TicketApproval,
    TicketApprovalAction,
    TicketStatus,
    WatchlistStatus,
    WorkflowConfig,
    WorkflowStatus,
)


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


def test_positive_path_produces_approved_ticket() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        previous_state=EpisodeState.POLICY_REPRICING_START,
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.READY_FOR_EXECUTION
    assert result.regime_decision.regime_state == RegimeState.SHORT_EUR_FAVORABLE
    assert result.execution_risk_ticket is not None
    assert result.execution_risk_ticket.status == TicketStatus.APPROVED
    assert result.episode_snapshot.episode_state == EpisodeState.MISPRICING_WINDOW
    assert result.watchlist_item.watchlist_status == WatchlistStatus.HIGH_PRIORITY
    assert result.gatekeeping_decision.overall_gate.value in {"amber", "green"}
    assert result.execution_risk_ticket.position_tier.value in {"starter", "half"}
    assert result.execution_risk_ticket.execution_signal == "manual_only"
    assert "M1.5 Regime Layer" in result.stage_snapshots
    assert "M6 Execution Risk Ticket" in result.stage_snapshots


def test_basis_deviation_prevents_green_gate() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    widened_basis = _sample_ibkr()
    widened_basis = IBKRExecutionSnapshot(
        as_of=widened_basis.as_of,
        front_contract=widened_basis.front_contract,
        expiry=widened_basis.expiry,
        days_to_expiry=widened_basis.days_to_expiry,
        bid=1.0890,
        ask=1.0892,
        last=1.0891,
        bar_open=1.0900,
        bar_high=1.0904,
        bar_low=1.0888,
        bar_close=1.0891,
        session_vwap=1.0897,
    )

    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=widened_basis,
    )

    assert result.market_context.basis_deviation_flag is True
    assert result.gatekeeping_decision.overall_gate.value != "green"


def test_gate_rejection_stops_before_ticket_generation() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.REJECT),
    )

    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None
    assert "M6 Execution Risk Ticket" not in result.stage_snapshots


def test_red_gate_blocks_ticket_generation() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    near_expiry = IBKRExecutionSnapshot(
        as_of=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        front_contract="6EH6",
        expiry=date(2026, 3, 16),
        days_to_expiry=1,
        bid=1.0830,
        ask=1.0831,
        last=1.0830,
        bar_open=1.0845,
        bar_high=1.0848,
        bar_low=1.0829,
        bar_close=1.0830,
        session_vwap=1.0838,
    )

    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=near_expiry,
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )

    assert result.gatekeeping_decision.overall_gate.value == "red"
    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None
    assert "M6 Execution Risk Ticket" not in result.stage_snapshots


def test_exhausted_episode_can_reseed_under_same_regime() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        previous_state=EpisodeState.EPISODE_EXHAUSTED,
    )

    assert result.regime_decision.regime_state == RegimeState.SHORT_EUR_FAVORABLE
    assert result.episode_snapshot.episode_reseed_eligible is True
    assert result.watchlist_item.window_reseed_flag is True


def test_event_override_is_written_into_override_log() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    overridden_research = LSEGResearchSnapshot(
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
        event_name="ECB bridge gap",
        hours_to_event=8.0,
        event_bias=-0.6,
        event_override=EventOverride(
            enabled=True,
            event_name="ECB bridge gap",
            event_time_utc=datetime(2026, 3, 15, 16, 0, tzinfo=timezone.utc),
            hours_to_event=8.0,
            event_bias=-0.6,
            source_type="manual_bridge",
            reason_code=EventOverrideReasonCode.LSEG_CALENDAR_GAP,
            entered_by="ops_user",
            entered_at=datetime(2026, 3, 15, 7, 55, tzinfo=timezone.utc),
            expires_at=datetime(2026, 3, 15, 18, 0, tzinfo=timezone.utc),
        ),
        override_log=(
            {
                "module_name": "M0 Data Adapter Layer",
                "override_field": "event_name",
                "original_value": "Live market snapshot",
                "new_value": "ECB bridge gap",
                "reason_code": "LSEG_CALENDAR_GAP",
                "timestamp": "2026-03-15T08:00:00+00:00",
            },
        ),
    )

    result = engine.run(
        research_snapshot=overridden_research,
        execution_snapshot=_sample_ibkr(),
    )

    override_entries = [entry for entry in result.audit_trail if entry.module == "override_log"]
    assert len(override_entries) == 1
    assert override_entries[0].payload["entries"][0]["override_field"] == "event_name"
    assert override_entries[0].payload["event_override"]["reason_code"] == "LSEG_CALENDAR_GAP"


def test_replay_mode_still_allows_missing_iv_for_regression() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    replay_missing_iv = LSEGResearchSnapshot(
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
        eurusd_implied_vol_pct=None,
        event_name="ECB repricing after dovish CPI surprise",
        hours_to_event=18.0,
        event_bias=-0.75,
        data_mode="replay",
    )

    result = engine.run(
        research_snapshot=replay_missing_iv,
        execution_snapshot=_sample_ibkr(),
    )

    assert result.status == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.watchlist_item.iv_state.value == "neutral"
    assert result.research_risk_template.draft_confidence == "low"
