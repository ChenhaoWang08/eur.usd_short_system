from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from short_eur_system import (
    EpisodeState,
    GateColor,
    GateApproval,
    GateApprovalAction,
    ShortEurWorkflowEngine,
    TicketStatus,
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


def _assert_v1_5_canonical_surfaces(result) -> None:
    assert result.market_context.m0_contract is not None
    assert result.market_context.m0_contract.contract_version == "m0.v1"
    assert result.valuation_output is not None
    assert result.valuation_output.contract_version == "valuation.v1"
    assert result.event_driver_pack.evidence_contract is not None
    assert result.event_driver_pack.evidence_contract.contract_version == "m1.v1"
    assert result.regime_decision.decision_contract is not None
    assert result.regime_decision.decision_contract.contract_version == "m1_5.v1"
    assert result.regime_decision.decision_contract.provenance["valuation_canonical_input"] is True
    assert result.regime_decision.decision_contract.evidence_trace["valuation_input_mode"] == "valuation_output.derived"
    assert result.episode_snapshot.ticketable_state is True
    assert result.watchlist_item.tactical_fair_value_proxy is not None
    assert result.watchlist_item.tactical_fair_value_proxy.contract_version == "m3.v1"
    assert result.watchlist_item.setup_contract is not None
    assert result.watchlist_item.setup_contract.contract_version == "m3_setup.v1"
    assert result.research_risk_template.execution_reference_zone is not None
    assert result.research_risk_template.execution_reference_zone.contract_version == "m4.v1"
    assert result.research_risk_template.risk_template_contract is not None
    assert result.research_risk_template.risk_template_contract.contract_version == "m4_risk.v1"
    assert result.gatekeeping_decision.decision_contract is not None
    assert result.gatekeeping_decision.decision_contract.contract_version == "m5.v1"
    assert result.workflow_contract is not None
    assert result.workflow_contract.contract_version == "workflow.v1"
    assert result.stage_snapshots["M0 Data Adapter Layer"]["m0_contract"]["contract_version"] == "m0.v1"
    assert result.stage_snapshots["Stage 2 Valuation Mainline"]["contract_version"] == "valuation.v1"
    assert result.stage_snapshots["M1 Driver Pack"]["evidence_contract"]["contract_version"] == "m1.v1"
    assert result.stage_snapshots["M1.5 Regime Layer"]["decision_contract"]["contract_version"] == "m1_5.v1"
    assert result.stage_snapshots["M5 Final Gatekeeping Engine"]["decision_contract"]["contract_version"] == "m5.v1"
    assert result.stage_snapshots["Workflow Approval Binding"]["contract_version"] == "workflow.v1"
    if result.execution_risk_ticket is not None:
        assert result.execution_risk_ticket.admission_contract is not None
        assert result.stage_snapshots["M6 Execution Risk Ticket"]["admission_contract"]["contract_version"] == "m6.v1"
        assert result.execution_risk_ticket.ticketability_contract is not None
        assert result.execution_risk_ticket.ticketability_contract.contract_version == "m6_ticketability.v1"


def _assert_v1_5_compatibility_mappings(result) -> None:
    assert result.market_context.metadata_context is not None
    assert result.market_context.metadata_context.bridge_posture["valuation_context"]["direct_consumer_reads_allowed"] is False
    assert result.watchlist_item.fair_value_proxy == result.watchlist_item.tactical_fair_value_proxy.proxy_value
    assert (
        result.research_risk_template.research_entry_zone
        == result.research_risk_template.execution_reference_zone.zone_bounds
    )
    assert result.research_risk_template.risk_template_contract.entry_reference_zone == result.research_risk_template.execution_reference_zone.zone_bounds
    assert result.thesis_snapshot.episode_state == result.episode_snapshot.episode_state


def test_acceptance_positive_replay_runs_m0_to_m6() -> None:
    result = _run_fixture(
        "positive_typical_mispricing.json",
        gate_action=GateApprovalAction.APPROVE,
        ticket_action=TicketApprovalAction.APPROVE,
    )

    assert result.status == WorkflowStatus.READY_FOR_EXECUTION
    _assert_v1_5_canonical_surfaces(result)
    _assert_v1_5_compatibility_mappings(result)
    assert result.market_context.signal_object == "EUR/USD spot"
    assert result.market_context.execution_object == "EUR futures front contract"
    assert result.market_context.runtime_mode == "replay"
    assert result.execution_risk_ticket is not None
    assert result.execution_risk_ticket.admission_contract is not None
    assert result.execution_risk_ticket.admission_contract.contract_version == "m6.v1"
    assert result.execution_risk_ticket.execution_signal == "manual_only"
    assert result.execution_risk_ticket.status == TicketStatus.APPROVED
    assert result.watchlist_item.watchlist_status.value == "high_priority"
    assert result.watchlist_item.setup_contract.setup_state == "draftable"
    assert result.gatekeeping_decision.overall_gate.value in {"amber", "green"}
    assert result.gatekeeping_decision.decision_contract.approval_recommendation in {
        "manual_gate_ready",
        "manual_review_starter",
    }
    assert result.workflow_contract.current_state == WorkflowStatus.READY_FOR_EXECUTION
    assert result.workflow_contract.applied_actions == ("gate_approve", "ticket_approve")
    assert "M0 Data Adapter Layer" in result.stage_snapshots
    assert "M1.5 Regime Layer" in result.stage_snapshots
    assert "M6 Execution Risk Ticket" in result.stage_snapshots
    assert "Workflow Approval Binding" in result.stage_snapshots


def test_acceptance_replay_waiting_ticket_approval_preserves_m6_pending_contract() -> None:
    result = _run_fixture(
        "positive_typical_mispricing.json",
        gate_action=GateApprovalAction.APPROVE,
    )

    assert result.status == WorkflowStatus.WAITING_TICKET_APPROVAL
    _assert_v1_5_canonical_surfaces(result)
    _assert_v1_5_compatibility_mappings(result)
    assert result.execution_risk_ticket is not None
    assert result.execution_risk_ticket.status == TicketStatus.PENDING_APPROVAL
    assert result.execution_risk_ticket.admission_contract is not None
    assert result.execution_risk_ticket.admission_contract.admission_outcome == "admitted_pending_approval"
    assert result.execution_risk_ticket.admission_contract.pending_approval_formalized is True
    assert result.execution_risk_ticket.ticketability_contract is not None
    assert result.execution_risk_ticket.ticketability_contract.ticketable_state is True
    assert result.execution_risk_ticket.ticketability_contract.approval_handoff_state == "waiting_ticket_approval"
    assert result.workflow_contract.current_state == WorkflowStatus.WAITING_TICKET_APPROVAL
    assert result.workflow_contract.next_legal_actions == ("ticket_approve", "ticket_reject")


def test_acceptance_degraded_replay_keeps_basis_flag_and_blocks_green() -> None:
    result = _run_fixture("basis_deviation_degraded.json")

    assert result.status == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.market_context.m0_contract is not None
    assert result.market_context.m0_contract.contract_version == "m0.v1"
    assert result.market_context.basis_deviation_flag is True
    assert result.gatekeeping_decision.overall_gate.value != "green"
    assert result.execution_risk_ticket is None
    assert result.workflow_contract is not None
    assert result.workflow_contract.current_state == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.workflow_contract.next_legal_actions == (
        "gate_approve",
        "gate_downgrade",
        "gate_reject",
    )


def test_acceptance_negative_replay_red_gate_blocks_ticket_even_if_approved() -> None:
    result = _run_fixture(
        "red_gate_contract_too_close.json",
        gate_action=GateApprovalAction.APPROVE,
    )

    assert result.gatekeeping_decision.overall_gate.value == "red"
    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None
    assert result.gatekeeping_decision.decision_contract is not None
    assert "contract_too_close" in result.gatekeeping_decision.decision_contract.blocker_reasons
    assert result.workflow_contract is not None
    assert result.workflow_contract.current_state == WorkflowStatus.REJECTED
    assert result.workflow_contract.illegal_action_attempts == ("gate_approve_blocked_by_red_gate",)
    assert result.workflow_contract.rejection_reason == "upstream_red_gate_blocks_gate_progression"
    assert "M6 Execution Risk Ticket" not in result.stage_snapshots


def test_acceptance_blocking_replay_gate_reject_stops_chain() -> None:
    result = _run_fixture(
        "positive_typical_mispricing.json",
        gate_action=GateApprovalAction.REJECT,
    )

    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None
    assert result.workflow_contract is not None
    assert result.workflow_contract.rejection_reason == "gate_rejected"
    assert result.workflow_contract.applied_actions == ("gate_reject",)
    assert "M6 Execution Risk Ticket" not in result.stage_snapshots


def test_acceptance_reseed_replay_reopens_watchlist_under_same_regime() -> None:
    result = _run_fixture(
        "positive_typical_mispricing.json",
        previous_state=EpisodeState.EPISODE_EXHAUSTED,
    )

    assert result.episode_snapshot.episode_reseed_eligible is True
    assert result.episode_snapshot.transition_legal is True
    assert result.watchlist_item.window_reseed_flag is True
    assert result.thesis_snapshot.episode_state == result.episode_snapshot.episode_state


def test_acceptance_replay_partial_quote_fallback_is_metadata_only_and_not_ticketable() -> None:
    research_snapshot, execution_snapshot = _load_payload(FIXTURES_DIR / "positive_typical_mispricing.json")
    fallback_execution = replace(
        execution_snapshot,
        fallback_applied=True,
        fallback_reason="bid_missing",
        quote_reference_type="partial_live_quote",
        quote_quality_status="partial_live_quote",
        execution_price_reference="synthetic_from_partial_live_quote",
    )

    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=research_snapshot,
        execution_snapshot=fallback_execution,
    )

    assert result.market_context.m0_contract is not None
    assert result.market_context.m0_contract.admission_status == "degraded"
    assert result.market_context.m0_contract.provenance["quote_fallback_canonical_execution_allowed"] is False
    assert result.gatekeeping_decision.overall_gate == GateColor.RED
    assert result.gatekeeping_decision.decision_contract is not None
    assert "execution_reference_not_canonical" in result.gatekeeping_decision.decision_contract.blocker_reasons
    assert result.status == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.execution_risk_ticket is None


def test_acceptance_replay_historical_close_fallback_is_explicit_canonical_exception() -> None:
    research_snapshot, execution_snapshot = _load_payload(FIXTURES_DIR / "positive_typical_mispricing.json")
    fallback_execution = replace(
        execution_snapshot,
        fallback_applied=True,
        fallback_reason="bid_ask_last_missing",
        quote_reference_type="historical_bar_close",
        quote_quality_status="fallback_bar_close",
        execution_price_reference="historical_bar_close",
    )

    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=research_snapshot,
        execution_snapshot=fallback_execution,
    )

    assert result.market_context.m0_contract is not None
    assert result.market_context.m0_contract.admission_status == "eligible"
    assert (
        result.market_context.m0_contract.provenance["quote_fallback_policy_classification"]
        == "allowed_canonical_replay_reference"
    )
    assert result.gatekeeping_decision.decision_contract is not None
    assert "execution_reference_not_canonical" not in result.gatekeeping_decision.decision_contract.blocker_reasons
