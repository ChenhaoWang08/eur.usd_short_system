from __future__ import annotations

from dataclasses import replace

from short_eur_system import (
    GateApproval,
    GateApprovalAction,
    ShortEurWorkflowEngine,
    WorkflowConfig,
)
from short_eur_system.serialization import to_serializable
from tests.unit.test_m6_admission_contract import _sample_ibkr, _sample_lseg


def _logs_by_type(result) -> dict[str, dict]:
    return {event["event_type"]: event for event in result.structured_logs}


def test_structured_logs_cover_v1_5_canonical_surfaces_on_positive_run() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )
    logs = _logs_by_type(result)

    assert logs["m0_context_boundary_log"]["payload"]["canonical_contract_version"] == "m0.v1"
    assert logs["m0_context_boundary_log"]["payload"]["canonical_surface"] == "integrity_contract"
    assert logs["m0_context_boundary_log"]["payload"]["metadata_context_contract_version"] == "metadata.v1"
    assert logs["m0_context_boundary_log"]["payload"]["metadata_context_present"] is True
    assert logs["valuation_mainline_log"]["payload"]["canonical_contract_version"] == "valuation.v1"
    assert logs["m1_evidence_log"]["payload"]["canonical_contract_version"] == "m1.v1"
    assert logs["regime_decision_log"]["payload"]["canonical_contract_version"] == "m1_5.v1"
    assert logs["m3_valuation_watchlist_log"]["payload"]["canonical_contract_version"] == "m3_setup.v1"
    assert logs["execution_reference_zone_log"]["payload"]["canonical_contract_version"] == "m4_risk.v1"
    assert logs["gate_decision_log"]["payload"]["canonical_contract_version"] == "m5.v1"
    assert logs["ticket_admission_log"]["payload"]["canonical_contract_version"] == "m6_ticketability.v1"
    assert logs["workflow_binding_log"]["payload"]["canonical_contract_version"] == "workflow.v1"


def test_structured_logs_show_canonical_vs_compatibility_mapping_for_m3_and_m4() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    logs = _logs_by_type(result)

    valuation_payload = logs["valuation_mainline_log"]["payload"]
    assert valuation_payload["canonical_surface"] == "rates_relative_fair_value_output"
    assert valuation_payload["fallback_state"] == "none"
    assert valuation_payload["availability_status"] == "derived"
    assert valuation_payload["compatibility_surfaces"] == ["valuation_context_sidecar"]

    m3_payload = logs["m3_valuation_watchlist_log"]["payload"]
    assert m3_payload["canonical_surface"] == "setup_qualification_contract"
    assert m3_payload["compatibility_mapping_visible"] is True
    assert m3_payload["fallback_state"] == "none"
    assert m3_payload["availability_status"] == "draftable"
    assert m3_payload["setup_tier"] == "half"
    assert m3_payload["compatibility_mappings"]["fair_value_proxy_matches_proxy_value"] is True

    m4_payload = logs["execution_reference_zone_log"]["payload"]
    assert m4_payload["canonical_surface"] == "risk_template_contract"
    assert m4_payload["compatibility_mapping_visible"] is True
    assert m4_payload["fallback_state"] == "compatibility_mapped"
    assert m4_payload["availability_status"] == "complete"
    assert m4_payload["compatibility_mappings"]["research_entry_zone_matches_zone_bounds"] is True


def test_structured_logs_capture_pending_approval_and_workflow_next_actions() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )
    logs = _logs_by_type(result)

    m6_payload = logs["ticket_admission_log"]["payload"]
    assert m6_payload["availability_status"] == "ticketable"
    assert m6_payload["pending_approval_formalized"] is True
    assert m6_payload["approval_handoff_state"] == "waiting_ticket_approval"
    assert m6_payload["next_legal_actions"] == ["ticket_approve", "ticket_reject"]

    workflow_payload = logs["workflow_binding_log"]["payload"]
    assert workflow_payload["availability_status"] == "waiting_ticket_approval"
    assert workflow_payload["next_legal_actions"] == ["ticket_approve", "ticket_reject"]
    assert workflow_payload["legality_state"] == "legal"


def test_structured_logs_capture_red_gate_non_progression_and_illegal_workflow_action() -> None:
    red_gate_result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(front_contract="6EH6", days_to_expiry=1),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )
    logs = _logs_by_type(red_gate_result)

    gate_payload = logs["gate_decision_log"]["payload"]
    assert "contract_too_close" in gate_payload["reason_codes"]
    assert gate_payload["legality_state"] == "blocked"

    workflow_payload = logs["workflow_binding_log"]["payload"]
    assert workflow_payload["legality_state"] == "illegal_attempt_present"
    assert "gate_approve_blocked_by_red_gate" in workflow_payload["reason_codes"]
    assert workflow_payload["availability_status"] == "rejected"


def test_structured_logs_no_longer_emit_event_override_audit() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )
    serialized = to_serializable(result)
    logs = _logs_by_type(result)

    assert "event_override_bridge_log" not in logs
    assert all(event["event_type"] != "event_override_bridge_log" for event in serialized["structured_logs"])
    assert logs["m0_context_boundary_log"]["payload"]["fallback_state"] == "none"


def test_m0_observability_payload_prioritizes_metadata_context_source_trace() -> None:
    config = WorkflowConfig()
    engine = ShortEurWorkflowEngine(config)
    context = engine.data_adapter.run(_sample_lseg(), _sample_ibkr())
    assert context.metadata_context is not None
    forced_metadata = replace(
        context.metadata_context,
        provider_diagnostics={
            **context.metadata_context.provider_diagnostics,
            "research_source_tag": "META_RESEARCH",
            "execution_source_tag": "META_EXECUTION",
        },
    )
    context = replace(context, metadata_context=forced_metadata)

    payload = engine._structured_log_payload(
        stage="M0 Data Adapter Layer",
        artifact=context,
    )

    assert payload["source_trace"]["research_source_tag"] == "META_RESEARCH"
    assert payload["source_trace"]["execution_source_tag"] == "META_EXECUTION"


def test_m0_structured_log_classifies_replay_partial_quote_fallback_as_metadata_only() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(
            fallback_applied=True,
            fallback_reason="bid_missing",
            quote_reference_type="partial_live_quote",
            quote_quality_status="partial_live_quote",
            execution_price_reference="synthetic_from_partial_live_quote",
        ),
    )
    logs = _logs_by_type(result)
    payload = logs["m0_context_boundary_log"]["payload"]

    assert payload["fallback_state"] == "quote_fallback_degraded_metadata_only"
    assert payload["availability_status"] == "degraded"
    assert "M0_QUOTE_FALLBACK_METADATA_ONLY" in payload["reason_codes"]
    assert "execution_quote_fallback_metadata_only" in payload["anomaly_flags"]
