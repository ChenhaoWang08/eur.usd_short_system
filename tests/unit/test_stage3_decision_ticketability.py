from __future__ import annotations

from dataclasses import replace

from short_eur_system import (
    GateApproval,
    GateApprovalAction,
    RegimeState,
    ShortEurWorkflowEngine,
    WorkflowConfig,
)
from short_eur_system.m0_data_adapter import DataAdapterLayer
from short_eur_system.m1_5_regime_layer import RegimeLayerEngine
from short_eur_system.m1_event_driver import EventDriverPackEngine
from short_eur_system.m2_thesis_state_machine import EpisodeStateMachine
from short_eur_system.m3_mispricing_watchlist import MispricingWatchlistEngine
from short_eur_system.m4_research_risk_template import ResearchRiskTemplateEngine
from short_eur_system.m5_final_gatekeeping import FinalGatekeepingEngine
from short_eur_system.rates_relative_fair_value import RatesRelativeFairValueEngine
from tests.unit.test_m6_admission_contract import _sample_ibkr, _sample_lseg


def _build_chain():
    config = WorkflowConfig()
    context = DataAdapterLayer(config).run(_sample_lseg(), _sample_ibkr())
    valuation_output = RatesRelativeFairValueEngine(config).run(context)
    driver_pack = EventDriverPackEngine(config).run(context)
    regime = RegimeLayerEngine(config).run(context, driver_pack, valuation_output)
    episode = EpisodeStateMachine(config).run(context, driver_pack, regime, valuation_output)
    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, regime, episode, valuation_output)
    draft = ResearchRiskTemplateEngine(config).run(context, watchlist, regime, episode, valuation_output)
    gate = FinalGatekeepingEngine(config).run(context, regime, episode, watchlist, draft, valuation_output)
    return config, context, valuation_output, driver_pack, regime, episode, watchlist, draft, gate


def test_stage3_positive_path_exposes_setup_risk_gate_and_ticketability_contracts() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
    )

    assert result.watchlist_item.setup_contract is not None
    assert result.watchlist_item.setup_contract.setup_state == "draftable"
    assert result.watchlist_item.setup_contract.setup_tier == "half"
    assert result.watchlist_item.setup_contract.regime_valuation_alignment_state == "aligned"

    assert result.research_risk_template.risk_template_contract is not None
    assert result.research_risk_template.risk_template_contract.template_quality_state == "complete"
    assert result.research_risk_template.risk_template_contract.expected_reversion_path == "spot_to_fair_value_lower"

    assert result.gatekeeping_decision.decision_contract is not None
    assert result.gatekeeping_decision.decision_contract.approval_recommendation in {
        "manual_gate_ready",
        "manual_review_starter",
    }
    assert result.gatekeeping_decision.decision_contract.gate_summary is not None

    assert result.execution_risk_ticket is not None
    assert result.execution_risk_ticket.ticketability_contract is not None
    assert result.execution_risk_ticket.ticketability_contract.draftable_state is True
    assert result.execution_risk_ticket.ticketability_contract.ticketable_state is True
    assert result.execution_risk_ticket.ticketability_contract.approval_handoff_state == "waiting_ticket_approval"


def test_stage3_neutral_regime_caps_setup_without_hiding_alignment_reason() -> None:
    config, context, valuation_output, driver_pack, regime, episode, _, _, _ = _build_chain()
    neutral_regime = replace(regime, regime_state=RegimeState.NEUTRAL)

    watchlist = MispricingWatchlistEngine(config).run(context, driver_pack, neutral_regime, episode, valuation_output)

    assert watchlist.setup_contract is not None
    assert watchlist.setup_contract.regime_valuation_alignment_state == "degraded"
    assert watchlist.setup_contract.alignment_downgrade == "neutral_regime_caps_setup"
    assert watchlist.setup_contract.setup_state == "watchlist"


def test_stage3_missing_zone_is_explained_as_template_missing_dependency() -> None:
    config, context, valuation_output, _, regime, episode, watchlist, _, _ = _build_chain()
    missing_zone_watchlist = replace(watchlist, entry_reference_zone_research=None)

    draft = ResearchRiskTemplateEngine(config).run(
        context,
        missing_zone_watchlist,
        regime,
        episode,
        valuation_output,
    )

    assert draft.risk_template_contract is not None
    assert draft.risk_template_contract.template_quality_state == "missing_dependency"
    assert "execution_reference_zone_missing" in draft.risk_template_contract.template_missing_fields


def test_stage3_gate_surfaces_setup_and_template_context_in_summary() -> None:
    _, context, valuation_output, _, regime, episode, watchlist, draft, _ = _build_chain()

    gate = FinalGatekeepingEngine(WorkflowConfig()).run(
        context,
        regime,
        episode,
        watchlist,
        draft,
        valuation_output,
    )

    assert gate.decision_contract is not None
    assert gate.decision_contract.gate_confidence is not None
    assert "setup_state=draftable" in gate.decision_contract.gate_summary
    assert "template_quality=complete" in gate.decision_contract.gate_summary
