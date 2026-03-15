from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from .config import WorkflowConfig
from .domain import (
    AuditEntry,
    ExecutionRiskTicket,
    GateColor,
    GateApproval,
    GateApprovalAction,
    GatekeepingDecision,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    SuggestedTier,
    ThesisState,
    TicketApproval,
    TicketApprovalAction,
    TicketStatus,
    WorkflowResult,
    WorkflowStatus,
)
from .m0_data_adapter import DataAdapterLayer
from .m1_event_driver import EventDriverPackEngine
from .m2_thesis_state_machine import ThesisStateMachine
from .m3_mispricing_watchlist import MispricingWatchlistEngine
from .m4_research_risk_template import ResearchRiskTemplateEngine
from .m5_final_gatekeeping import FinalGatekeepingEngine
from .m6_execution_risk_ticket import ExecutionRiskTicketEngine
from .serialization import to_serializable


_TIER_ORDER = [
    SuggestedTier.TIER_1,
    SuggestedTier.TIER_2,
    SuggestedTier.TIER_3,
    SuggestedTier.NO_TRADE,
]


def _downgrade_tier(tier: SuggestedTier) -> SuggestedTier:
    try:
        index = _TIER_ORDER.index(tier)
    except ValueError:
        return SuggestedTier.NO_TRADE
    return _TIER_ORDER[min(index + 1, len(_TIER_ORDER) - 1)]


class ShortEurWorkflowEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config
        self.data_adapter = DataAdapterLayer(config)
        self.event_driver = EventDriverPackEngine(config)
        self.thesis_state_machine = ThesisStateMachine(config)
        self.watchlist_engine = MispricingWatchlistEngine(config)
        self.research_risk_engine = ResearchRiskTemplateEngine(config)
        self.gatekeeping_engine = FinalGatekeepingEngine(config)
        self.execution_ticket_engine = ExecutionRiskTicketEngine(config)

    def run(
        self,
        research_snapshot: LSEGResearchSnapshot,
        execution_snapshot: IBKRExecutionSnapshot,
        previous_state: ThesisState = ThesisState.NEUTRAL,
        gate_approval: GateApproval | None = None,
        ticket_approval: TicketApproval | None = None,
        now: datetime | None = None,
    ) -> WorkflowResult:
        audit_trail: list[AuditEntry] = []
        stage_snapshots: dict[str, dict[str, object]] = {}

        def record(stage: str, summary: str, artifact: object) -> None:
            payload = to_serializable(artifact)
            stage_snapshots[stage] = payload
            audit_trail.append(
                AuditEntry(
                    recorded_at=now or max(research_snapshot.as_of, execution_snapshot.as_of),
                    module=stage,
                    summary=summary,
                    payload=payload,
                )
            )

        market_context = self.data_adapter.run(research_snapshot, execution_snapshot, now=now)
        record(
            "M0 Data Adapter Layer",
            "Standardized research and execution snapshots with explicit basis handling.",
            market_context,
        )

        event_driver_pack = self.event_driver.run(market_context)
        record(
            "M1 Event Driver Pack",
            "Scored front-end repricing, curve confirmation, event window, and vol regime.",
            event_driver_pack,
        )

        thesis_snapshot = self.thesis_state_machine.run(
            market_context,
            event_driver_pack,
            previous_state=previous_state,
        )
        record(
            "M2 Thesis State Machine",
            "Updated the Short EUR thesis state.",
            thesis_snapshot,
        )

        watchlist_item = self.watchlist_engine.run(
            market_context,
            event_driver_pack,
            thesis_snapshot,
        )
        record(
            "M3 Mispricing & Watchlist Engine",
            "Translated thesis conviction into a quantifiable watchlist state.",
            watchlist_item,
        )

        research_risk_template = self.research_risk_engine.run(market_context, watchlist_item)
        record(
            "M4 Research Risk Template",
            "Built spot-language risk template for later futures translation.",
            research_risk_template,
        )

        gatekeeping_decision = self.gatekeeping_engine.run(
            market_context,
            thesis_snapshot,
            watchlist_item,
        )
        record(
            "M5 Final Gatekeeping Engine",
            "Generated final gate color and suggested execution tier.",
            gatekeeping_decision,
        )

        execution_risk_ticket: ExecutionRiskTicket | None = None
        status = WorkflowStatus.WAITING_GATE_APPROVAL

        if gate_approval is None:
            return WorkflowResult(
                status=status,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                thesis_snapshot=thesis_snapshot,
                watchlist_item=watchlist_item,
                research_risk_template=research_risk_template,
                gatekeeping_decision=gatekeeping_decision,
                gate_approval=None,
                execution_risk_ticket=None,
                ticket_approval=ticket_approval,
                audit_trail=tuple(audit_trail),
                stage_snapshots=stage_snapshots,
            )

        record("Gate Approval", "Applied manual gate approval.", gate_approval)
        if gate_approval.action == GateApprovalAction.REJECT:
            return WorkflowResult(
                status=WorkflowStatus.REJECTED,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                thesis_snapshot=thesis_snapshot,
                watchlist_item=watchlist_item,
                research_risk_template=research_risk_template,
                gatekeeping_decision=gatekeeping_decision,
                gate_approval=gate_approval,
                execution_risk_ticket=None,
                ticket_approval=ticket_approval,
                audit_trail=tuple(audit_trail),
                stage_snapshots=stage_snapshots,
            )

        approved_tier = self._resolve_approved_tier(
            gatekeeping_decision=gatekeeping_decision,
            gate_approval=gate_approval,
        )
        execution_risk_ticket = self.execution_ticket_engine.run(
            market_context,
            gatekeeping_decision,
            approved_tier,
            research_risk_template,
        )
        record(
            "M6 Execution Risk Ticket",
            "Translated spot risk template into futures ticket semantics.",
            execution_risk_ticket,
        )

        if gatekeeping_decision.color == GateColor.RED:
            execution_risk_ticket = replace(
                execution_risk_ticket,
                status=TicketStatus.REJECTED,
                notes=execution_risk_ticket.notes
                + (
                    "Final gate is red; this ticket is retained as a no-trade conclusion only.",
                ),
            )
            record(
                "Ticket Status",
                "Marked the execution ticket as rejected because final gate is red.",
                execution_risk_ticket,
            )
            return WorkflowResult(
                status=WorkflowStatus.REJECTED,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                thesis_snapshot=thesis_snapshot,
                watchlist_item=watchlist_item,
                research_risk_template=research_risk_template,
                gatekeeping_decision=gatekeeping_decision,
                gate_approval=gate_approval,
                execution_risk_ticket=execution_risk_ticket,
                ticket_approval=None,
                audit_trail=tuple(audit_trail),
                stage_snapshots=stage_snapshots,
            )

        if ticket_approval is None:
            return WorkflowResult(
                status=WorkflowStatus.WAITING_TICKET_APPROVAL,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                thesis_snapshot=thesis_snapshot,
                watchlist_item=watchlist_item,
                research_risk_template=research_risk_template,
                gatekeeping_decision=gatekeeping_decision,
                gate_approval=gate_approval,
                execution_risk_ticket=execution_risk_ticket,
                ticket_approval=None,
                audit_trail=tuple(audit_trail),
                stage_snapshots=stage_snapshots,
            )

        record("Ticket Approval", "Applied manual ticket approval.", ticket_approval)
        if ticket_approval.action == TicketApprovalAction.REJECT:
            execution_risk_ticket = replace(
                execution_risk_ticket,
                status=TicketStatus.REJECTED,
            )
            status = WorkflowStatus.REJECTED
        else:
            execution_risk_ticket = replace(
                execution_risk_ticket,
                status=TicketStatus.APPROVED,
            )
            status = WorkflowStatus.READY_FOR_EXECUTION

        record(
            "Ticket Status",
            "Updated the execution ticket status after manual approval.",
            execution_risk_ticket,
        )

        return WorkflowResult(
            status=status,
            market_context=market_context,
            event_driver_pack=event_driver_pack,
            thesis_snapshot=thesis_snapshot,
            watchlist_item=watchlist_item,
            research_risk_template=research_risk_template,
            gatekeeping_decision=gatekeeping_decision,
            gate_approval=gate_approval,
            execution_risk_ticket=execution_risk_ticket,
            ticket_approval=ticket_approval,
            audit_trail=tuple(audit_trail),
            stage_snapshots=stage_snapshots,
        )

    def _resolve_approved_tier(
        self,
        gatekeeping_decision: GatekeepingDecision,
        gate_approval: GateApproval,
    ) -> SuggestedTier:
        if gate_approval.approved_tier is not None:
            return gate_approval.approved_tier
        if gate_approval.action == GateApprovalAction.DOWNGRADE:
            return _downgrade_tier(gatekeeping_decision.suggested_tier)
        return gatekeeping_decision.suggested_tier
