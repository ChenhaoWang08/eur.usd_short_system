from __future__ import annotations

from pathlib import Path

from short_eur_system import (
    EpisodeState,
    GateApproval,
    GateApprovalAction,
    ShortEurWorkflowEngine,
    TicketApproval,
    TicketApprovalAction,
    WorkflowConfig,
    WorkflowStatus,
)
from short_eur_system.__main__ import _load_payload


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _run_fixture(
    fixture_name: str,
    *,
    previous_state: EpisodeState = EpisodeState.POLICY_REPRICING_START,
    gate_action: GateApprovalAction | None = None,
    ticket_action: TicketApprovalAction | None = None,
):
    research_snapshot, execution_snapshot = _load_payload(FIXTURES_DIR / fixture_name)
    engine = ShortEurWorkflowEngine(WorkflowConfig())
    gate_approval = GateApproval(action=gate_action) if gate_action else None
    ticket_approval = TicketApproval(action=ticket_action) if ticket_action else None
    return engine.run(
        research_snapshot=research_snapshot,
        execution_snapshot=execution_snapshot,
        previous_state=previous_state,
        gate_approval=gate_approval,
        ticket_approval=ticket_approval,
    )


def test_acceptance_positive_replay_runs_m0_to_m6() -> None:
    result = _run_fixture(
        "positive_typical_mispricing.json",
        gate_action=GateApprovalAction.APPROVE,
        ticket_action=TicketApprovalAction.APPROVE,
    )

    assert result.status == WorkflowStatus.READY_FOR_EXECUTION
    assert result.market_context.signal_object == "EUR/USD spot"
    assert result.market_context.execution_object == "EUR futures front contract"
    assert result.market_context.runtime_mode == "replay"
    assert result.execution_risk_ticket is not None
    assert result.execution_risk_ticket.execution_signal == "manual_only"
    assert result.watchlist_item.watchlist_status.value == "high_priority"
    assert result.gatekeeping_decision.overall_gate.value in {"amber", "green"}
    assert "M0 Data Adapter Layer" in result.stage_snapshots
    assert "M1.5 Regime Layer" in result.stage_snapshots
    assert "M6 Execution Risk Ticket" in result.stage_snapshots


def test_acceptance_degraded_replay_keeps_basis_flag_and_blocks_green() -> None:
    result = _run_fixture("basis_deviation_degraded.json")

    assert result.status == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.market_context.basis_deviation_flag is True
    assert result.gatekeeping_decision.overall_gate.value != "green"
    assert result.execution_risk_ticket is None


def test_acceptance_negative_replay_red_gate_blocks_ticket_even_if_approved() -> None:
    result = _run_fixture(
        "red_gate_contract_too_close.json",
        gate_action=GateApprovalAction.APPROVE,
    )

    assert result.gatekeeping_decision.overall_gate.value == "red"
    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None
    assert "M6 Execution Risk Ticket" not in result.stage_snapshots


def test_acceptance_blocking_replay_gate_reject_stops_chain() -> None:
    result = _run_fixture(
        "positive_typical_mispricing.json",
        gate_action=GateApprovalAction.REJECT,
    )

    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None
    assert "M6 Execution Risk Ticket" not in result.stage_snapshots


def test_acceptance_reseed_replay_reopens_watchlist_under_same_regime() -> None:
    result = _run_fixture(
        "positive_typical_mispricing.json",
        previous_state=EpisodeState.EPISODE_EXHAUSTED,
    )

    assert result.episode_snapshot.episode_reseed_eligible is True
    assert result.watchlist_item.window_reseed_flag is True
