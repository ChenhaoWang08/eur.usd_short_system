from __future__ import annotations

from datetime import date

from short_eur_system import (
    GateApproval,
    GateApprovalAction,
    ShortEurWorkflowEngine,
    TicketApproval,
    TicketApprovalAction,
    WorkflowConfig,
    WorkflowStatus,
)
from short_eur_system.serialization import to_serializable
from tests.unit.test_m6_admission_contract import _sample_ibkr, _sample_lseg


def test_workflow_contract_shape_is_present_on_waiting_gate_approval() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )

    assert result.workflow_contract is not None
    assert result.workflow_contract.contract_version == "workflow.v1"
    assert result.workflow_contract.current_state == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.workflow_contract.next_legal_actions == (
        "gate_approve",
        "gate_downgrade",
        "gate_reject",
    )
    assert ("waiting_ticket_approval", ("ticket_approve", "ticket_reject")) in result.workflow_contract.legal_action_matrix


def test_ticket_action_is_illegal_outside_waiting_ticket_approval() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.ticket_approval is None
    assert result.workflow_contract is not None
    assert result.workflow_contract.illegal_action_attempts == (
        "ticket_approve_outside_waiting_ticket_approval",
    )


def test_gate_and_ticket_actions_bind_legally_through_explicit_transition_trace() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.READY_FOR_EXECUTION
    assert result.gate_approval is not None
    assert result.ticket_approval is not None
    assert result.workflow_contract is not None
    assert result.workflow_contract.applied_actions == ("gate_approve", "ticket_approve")
    assert result.workflow_contract.illegal_action_attempts == ()
    assert result.workflow_contract.transition_trace == (
        "entered:waiting_gate_approval",
        "waiting_gate_approval --gate_approve--> waiting_ticket_approval",
        "waiting_ticket_approval --ticket_approve--> ready_for_execution",
    )


def test_gate_rejection_transition_is_explicit_and_blocks_follow_on_ticket_action() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.REJECT),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.REJECTED
    assert result.gate_approval is not None
    assert result.ticket_approval is None
    assert result.workflow_contract is not None
    assert result.workflow_contract.rejection_reason == "gate_rejected"
    assert result.workflow_contract.applied_actions == ("gate_reject",)
    assert result.workflow_contract.illegal_action_attempts == (
        "ticket_approve_outside_waiting_ticket_approval",
    )


def test_red_gate_approve_anomaly_is_prevented_and_marked_illegal() -> None:
    near_expiry = _sample_ibkr(front_contract="6EH6", expiry=date(2026, 3, 16), days_to_expiry=1)
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=near_expiry,
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.REJECTED
    assert result.gate_approval is None
    assert result.execution_risk_ticket is None
    assert result.workflow_contract is not None
    assert result.workflow_contract.rejection_reason == "upstream_red_gate_blocks_gate_progression"
    assert result.workflow_contract.illegal_action_attempts == ("gate_approve_blocked_by_red_gate",)


def test_workflow_contract_is_replay_visible_in_serialized_output() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )
    serialized = to_serializable(result)

    assert serialized["workflow_contract"]["contract_version"] == "workflow.v1"
    assert serialized["workflow_contract"]["current_state"] == "waiting_ticket_approval"
    assert serialized["stage_snapshots"]["Workflow Approval Binding"]["next_legal_actions"] == [
        "ticket_approve",
        "ticket_reject",
    ]
