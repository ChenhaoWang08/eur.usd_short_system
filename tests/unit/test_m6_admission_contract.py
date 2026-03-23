from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timezone

from short_eur_system import (
    GateColor,
    GateApproval,
    GateApprovalAction,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ShortEurWorkflowEngine,
    SuggestedTier,
    TicketApproval,
    TicketApprovalAction,
    TicketStatus,
    WorkflowConfig,
    WorkflowStatus,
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


def _build_chain(*, research_snapshot: LSEGResearchSnapshot | None = None, execution_snapshot: IBKRExecutionSnapshot | None = None):
    config = WorkflowConfig()
    research = _sample_lseg() if research_snapshot is None else research_snapshot
    execution = _sample_ibkr() if execution_snapshot is None else execution_snapshot
    context = DataAdapterLayer(config).run(research, execution)
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)
    research_draft = ResearchRiskTemplateEngine(config).run(context, watchlist, regime, episode, valuation_output)
    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, research_draft, valuation_output)
    return config, context, valuation_output, regime, episode, gate, research_draft


def test_m6_admission_contract_shape_is_present_on_admitted_ticket() -> None:
    config, context, _, regime, episode, gate, research_draft = _build_chain()

    ticket = ExecutionRiskTicketEngine(config).run(
        context,
        regime,
        episode,
        gate,
        SuggestedTier.STARTER,
        research_draft,
    )

    assert ticket.admission_contract is not None
    assert ticket.admission_contract.contract_version == "m6.v1"
    assert ticket.admission_contract.admission_eligible is True
    assert ticket.admission_contract.admission_outcome == "admitted_pending_approval"
    assert ticket.status == TicketStatus.PENDING_APPROVAL
    assert ticket.ticketability_contract is not None
    assert ticket.ticketability_contract.contract_version == "m6_ticketability.v1"
    assert ticket.ticketability_contract.ticketable_state is True


def test_m6_pending_approval_is_formalized_with_next_legal_actions() -> None:
    config, context, _, regime, episode, gate, research_draft = _build_chain()

    ticket = ExecutionRiskTicketEngine(config).run(
        context,
        regime,
        episode,
        gate,
        SuggestedTier.STARTER,
        research_draft,
    )

    assert ticket.admission_contract is not None
    assert ticket.admission_contract.pending_approval_formalized is True
    assert "awaits manual ticket approval" in ticket.admission_contract.pending_approval_semantics
    assert ticket.admission_contract.next_legal_actions == ("ticket_approve", "ticket_reject")
    assert ticket.ticketability_contract is not None
    assert ticket.ticketability_contract.approval_handoff_state == "waiting_ticket_approval"


def test_m6_minimum_admission_set_is_explicit_and_testable_on_non_admissible_case() -> None:
    config, context, _, regime, episode, gate, research_draft = _build_chain()
    missing_zone_draft = replace(
        research_draft,
        research_entry_zone=None,
        is_valid=False,
        execution_reference_zone=replace(
            research_draft.execution_reference_zone,
            zone_bounds=None,
            availability_status="missing",
        ),
    )

    admission = ExecutionRiskTicketEngine(config).evaluate_admission(
        context=context,
        regime_decision=regime,
        gatekeeping_decision=gate,
        approved_tier=SuggestedTier.STARTER,
        research_risk_template=missing_zone_draft,
        episode_snapshot=episode,
    )

    assert admission.minimum_admission_set
    assert admission.admission_eligible is False
    assert "research_draft_invalid" in admission.non_admissible_reasons
    assert "missing_research_entry_zone" in admission.non_admissible_reasons
    assert admission.next_legal_actions == ()


def test_null_ticket_clears_ticket_approval_from_workflow_result() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.WAITING_GATE_APPROVAL
    assert result.execution_risk_ticket is None
    assert result.ticket_approval is None


def test_red_gate_path_with_ticket_approval_keeps_null_ticket_and_clears_illegal_action() -> None:
    near_expiry = _sample_ibkr(front_contract="6EH6", expiry=date(2026, 3, 16), days_to_expiry=1)
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=near_expiry,
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    assert result.status == WorkflowStatus.REJECTED
    assert result.execution_risk_ticket is None
    assert result.ticket_approval is None


def test_m6_admission_contract_is_replay_visible_in_workflow_output() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )
    serialized = to_serializable(result)

    assert serialized["execution_risk_ticket"]["admission_contract"]["contract_version"] == "m6.v1"
    assert serialized["execution_risk_ticket"]["ticketability_contract"]["contract_version"] == "m6_ticketability.v1"
    assert (
        serialized["stage_snapshots"]["M6 Execution Risk Ticket"]["admission_contract"]["admission_outcome"]
        == "admitted_pending_approval"
    )


def test_m6_rejects_non_canonical_execution_reference_under_quote_fallback_policy() -> None:
    fallback_execution = _sample_ibkr(
        fallback_applied=True,
        fallback_reason="bid_missing",
        quote_reference_type="partial_live_quote",
        quote_quality_status="partial_live_quote",
        execution_price_reference="synthetic_from_partial_live_quote",
    )
    config, context, _, regime, episode, gate, research_draft = _build_chain(
        execution_snapshot=fallback_execution
    )
    gate_override = replace(gate, overall_gate=GateColor.AMBER)

    admission = ExecutionRiskTicketEngine(config).evaluate_admission(
        context=context,
        regime_decision=regime,
        gatekeeping_decision=gate_override,
        approved_tier=SuggestedTier.STARTER,
        research_risk_template=research_draft,
        episode_snapshot=episode,
    )

    assert admission.admission_eligible is False
    assert "execution_reference_not_canonical" in admission.non_admissible_reasons
