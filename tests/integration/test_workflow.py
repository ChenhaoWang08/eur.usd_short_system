from __future__ import annotations

from datetime import date, datetime, timezone

from short_eur_system import (
    GateApproval,
    GateApprovalAction,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    ThesisState,
    TicketApproval,
    TicketApprovalAction,
    TicketStatus,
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


def test_green_path_produces_approved_ticket() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        previous_state=ThesisState.MONITORING,
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.READY_FOR_EXECUTION
    assert result.execution_risk_ticket is not None
    assert result.execution_risk_ticket.status == TicketStatus.APPROVED
    assert result.gatekeeping_decision.color.value == "green"
    assert result.rollback_to("M3 Mispricing & Watchlist Engine")["status"] == "armed"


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
    assert result.gatekeeping_decision.color.value != "green"


def test_gate_rejection_stops_before_ticket_generation() -> None:
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    result = engine.run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.REJECT),
    )

    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None


def test_red_gate_still_emits_rejected_ticket_conclusion() -> None:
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

    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is not None
    assert result.execution_risk_ticket.status == TicketStatus.REJECTED
    assert result.execution_risk_ticket.tier.value == "no_trade"
    assert "M6 Execution Risk Ticket" in result.stage_snapshots
    assert "Ticket Status" in result.stage_snapshots
