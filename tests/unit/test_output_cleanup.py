from __future__ import annotations

from pathlib import Path

from short_eur_system import (
    GateApproval,
    GateApprovalAction,
    ShortEurWorkflowEngine,
    TicketApproval,
    TicketApprovalAction,
    WorkflowConfig,
)
from short_eur_system.__main__ import _load_payload
from short_eur_system.serialization import to_operator_view


def _contains_key(value, target: str) -> bool:
    if isinstance(value, dict):
        if target in value:
            return True
        return any(_contains_key(item, target) for item in value.values())
    if isinstance(value, list):
        return any(_contains_key(item, target) for item in value)
    return False


def test_operator_view_strips_metadata_surfaces_and_keeps_business_output() -> None:
    research_snapshot, execution_snapshot = _load_payload(Path("examples/sample_payload.json"))
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=research_snapshot,
        execution_snapshot=execution_snapshot,
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    serialized = to_operator_view(result)

    assert serialized["status"] == "ready_for_execution"
    assert serialized["market_context"]["research_market_snapshot"]["eurusd_spot"] == 1.082
    assert serialized["market_context"]["execution_market_snapshot"]["front_contract"] == "6EM6"
    assert serialized["execution_risk_ticket"]["execution_symbol"] == "6EM6"
    assert serialized["gatekeeping_decision"]["overall_gate"] in {"amber", "green"}

    for forbidden_key in (
        "admission_contract",
        "audit_trail",
        "contract_version",
        "data_mode",
        "decision_contract",
        "evidence_contract",
        "fetch_log",
        "metadata_context",
        "m0_contract",
        "notes",
        "provenance",
        "risk_template_contract",
        "source_tag",
        "stage_snapshots",
        "structured_logs",
        "ticketability_contract",
        "valuation_context",
        "workflow_contract",
    ):
        assert not _contains_key(serialized, forbidden_key)
