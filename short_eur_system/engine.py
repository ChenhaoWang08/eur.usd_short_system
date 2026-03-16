from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from .config import WorkflowConfig
from .domain import (
    AuditEntry,
    EpisodeSnapshot,
    ExecutionRiskTicket,
    GateApproval,
    GateApprovalAction,
    GateColor,
    GatekeepingDecision,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    RegimeDecision,
    SuggestedTier,
    EpisodeState,
    TicketApproval,
    TicketApprovalAction,
    TicketStatus,
    WorkflowResult,
    WorkflowStatus,
)
from .m0_data_adapter import DataAdapterLayer
from .m1_event_driver import EventDriverPackEngine
from .m1_5_regime_layer import RegimeLayerEngine
from .m2_thesis_state_machine import ThesisStateMachine
from .m3_mispricing_watchlist import MispricingWatchlistEngine
from .m4_research_risk_template import ResearchRiskTemplateEngine
from .m5_final_gatekeeping import FinalGatekeepingEngine
from .m6_execution_risk_ticket import ExecutionRiskTicketEngine
from .serialization import to_serializable


class ShortEurWorkflowEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config
        self.data_adapter = DataAdapterLayer(config)
        self.event_driver = EventDriverPackEngine(config)
        self.regime_layer = RegimeLayerEngine(config)
        self.thesis_state_machine = ThesisStateMachine(config)
        self.watchlist_engine = MispricingWatchlistEngine(config)
        self.research_risk_engine = ResearchRiskTemplateEngine(config)
        self.gatekeeping_engine = FinalGatekeepingEngine(config)
        self.execution_ticket_engine = ExecutionRiskTicketEngine(config)

    def run(
        self,
        research_snapshot: LSEGResearchSnapshot,
        execution_snapshot: IBKRExecutionSnapshot,
        previous_state: EpisodeState | None = None,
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
        if market_context.research_snapshot.override_log:
            record(
                "override_log",
                "Recorded structured event bridge override entries applied in M0.",
                {
                    "entries": market_context.research_snapshot.override_log,
                    "event_override": market_context.research_snapshot.event_override,
                },
            )

        event_driver_pack = self.event_driver.run(market_context)
        record(
            "M1 Driver Pack",
            "Generated front-end, spread, curve, and vol driver pack.",
            event_driver_pack,
        )

        regime_decision: RegimeDecision = self.regime_layer.run(market_context, event_driver_pack)
        record(
            "M1.5 Regime Layer",
            "Evaluated the research-layer short EUR macro regime without using realtime timing data.",
            regime_decision,
        )

        episode_snapshot: EpisodeSnapshot = self.thesis_state_machine.run(
            market_context,
            event_driver_pack,
            regime_decision,
            previous_state=previous_state,
        )
        record(
            "M2 Episode State Machine",
            "Updated the current tradable episode under the active regime.",
            episode_snapshot,
        )

        watchlist_item = self.watchlist_engine.run(
            market_context,
            event_driver_pack,
            regime_decision,
            episode_snapshot,
        )
        record(
            "M3 Mispricing & Watchlist Engine",
            "Mapped regime-aware and episode-aware driver alignment into a mispricing window watchlist.",
            watchlist_item,
        )

        research_risk_template = self.research_risk_engine.run(
            market_context,
            watchlist_item,
            regime_decision,
            episode_snapshot,
        )
        record(
            "M4 Research Risk Template",
            "Prepared research-layer entry zone with regime, episode, and event invalidations.",
            research_risk_template,
        )

        gatekeeping_decision = self.gatekeeping_engine.run(
            market_context,
            regime_decision,
            episode_snapshot,
            watchlist_item,
            research_risk_template,
        )
        record(
            "M5 Final Gatekeeping Engine",
            "Applied timing gate rule table to realtime execution data.",
            gatekeeping_decision,
        )

        if gate_approval is None:
            return WorkflowResult(
                status=WorkflowStatus.WAITING_GATE_APPROVAL,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                regime_decision=regime_decision,
                episode_snapshot=episode_snapshot,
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
        if gate_approval.action == GateApprovalAction.REJECT or gatekeeping_decision.overall_gate == GateColor.RED:
            return WorkflowResult(
                status=WorkflowStatus.REJECTED,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                regime_decision=regime_decision,
                episode_snapshot=episode_snapshot,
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
        if approved_tier == SuggestedTier.NONE:
            return WorkflowResult(
                status=WorkflowStatus.REJECTED,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                regime_decision=regime_decision,
                episode_snapshot=episode_snapshot,
                watchlist_item=watchlist_item,
                research_risk_template=research_risk_template,
                gatekeeping_decision=gatekeeping_decision,
                gate_approval=gate_approval,
                execution_risk_ticket=None,
                ticket_approval=ticket_approval,
                audit_trail=tuple(audit_trail),
                stage_snapshots=stage_snapshots,
            )

        execution_risk_ticket: ExecutionRiskTicket
        execution_risk_ticket = self.execution_ticket_engine.run(
            market_context,
            regime_decision,
            episode_snapshot,
            gatekeeping_decision,
            approved_tier,
            research_risk_template,
        )
        record(
            "M6 Execution Risk Ticket",
            "Generated final execution risk ticket from gate and research template.",
            execution_risk_ticket,
        )

        if ticket_approval is None:
            return WorkflowResult(
                status=WorkflowStatus.WAITING_TICKET_APPROVAL,
                market_context=market_context,
                event_driver_pack=event_driver_pack,
                regime_decision=regime_decision,
                episode_snapshot=episode_snapshot,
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
            execution_risk_ticket = replace(execution_risk_ticket, status=TicketStatus.REJECTED)
            status = WorkflowStatus.REJECTED
        else:
            execution_risk_ticket = replace(execution_risk_ticket, status=TicketStatus.APPROVED)
            status = WorkflowStatus.READY_FOR_EXECUTION

        record(
            "Ticket Status",
            "Updated the execution ticket status after manual ticket approval.",
            execution_risk_ticket,
        )

        return WorkflowResult(
            status=status,
            market_context=market_context,
            event_driver_pack=event_driver_pack,
            regime_decision=regime_decision,
            episode_snapshot=episode_snapshot,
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
        if gatekeeping_decision.overall_gate == GateColor.RED:
            return SuggestedTier.NONE
        if gate_approval.approved_tier is not None:
            return gate_approval.approved_tier
        if gatekeeping_decision.overall_gate == GateColor.AMBER:
            return SuggestedTier.STARTER
        if gate_approval.action == GateApprovalAction.DOWNGRADE:
            return SuggestedTier.STARTER
        return gatekeeping_decision.suggested_tier
