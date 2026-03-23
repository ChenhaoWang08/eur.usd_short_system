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
    WorkflowBindingContract,
    WorkflowResult,
    WorkflowStatus,
)
from .m0_data_adapter import DataAdapterLayer
from .m1_event_driver import EventDriverPackEngine
from .m1_5_regime_layer import RegimeLayerEngine
from .m2_thesis_state_machine import EpisodeStateMachine
from .m3_mispricing_watchlist import MispricingWatchlistEngine
from .m4_research_risk_template import ResearchRiskTemplateEngine
from .m5_final_gatekeeping import FinalGatekeepingEngine
from .m6_execution_risk_ticket import ExecutionRiskTicketEngine
from .rates_relative_fair_value import RatesRelativeFairValueEngine
from .serialization import to_serializable
from .structured_logging import build_log_event

_WORKFLOW_ACTION_MATRIX = (
    (
        WorkflowStatus.WAITING_GATE_APPROVAL.value,
        ("gate_approve", "gate_downgrade", "gate_reject"),
    ),
    (
        WorkflowStatus.WAITING_TICKET_APPROVAL.value,
        ("ticket_approve", "ticket_reject"),
    ),
    (WorkflowStatus.READY_FOR_EXECUTION.value, ()),
    (WorkflowStatus.REJECTED.value, ()),
)

_STRUCTURED_STAGE_EVENT_TYPES = {
    "M0 Data Adapter Layer": "m0_context_boundary_log",
    "Stage 2 Valuation Mainline": "valuation_mainline_log",
    "M1 Driver Pack": "m1_evidence_log",
    "M1.5 Regime Layer": "regime_decision_log",
    "M2 Episode State Machine": "episode_state_transition_log",
    "M3 Mispricing & Watchlist Engine": "m3_valuation_watchlist_log",
    "M4 Research Risk Template": "execution_reference_zone_log",
    "M5 Final Gatekeeping Engine": "gate_decision_log",
    "Gate Approval": "gate_approval_action_log",
    "M6 Execution Risk Ticket": "ticket_admission_log",
    "Ticket Approval": "ticket_approval_action_log",
    "Ticket Status": "ticket_status_log",
    "Workflow Approval Binding": "workflow_binding_log",
}


class ShortEurWorkflowEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config
        self.data_adapter = DataAdapterLayer(config)
        self.valuation_engine = RatesRelativeFairValueEngine(config)
        self.event_driver = EventDriverPackEngine(config)
        self.regime_layer = RegimeLayerEngine(config)
        self.episode_state_machine = EpisodeStateMachine(config)
        self.thesis_state_machine = self.episode_state_machine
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
        structured_logs: list[dict[str, object]] = []

        def record(
            stage: str,
            summary: str,
            artifact: object,
            *,
            regime_version_id: str | None = None,
            episode_version_id: str | None = None,
        ) -> None:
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
            event = build_log_event(
                module_name=stage,
                source_tag=self._structured_log_source_tag(stage, artifact),
                event_type=_STRUCTURED_STAGE_EVENT_TYPES.get(stage, "workflow_stage_log"),
                payload=to_serializable(
                    self._structured_log_payload(
                        stage=stage,
                        artifact=artifact,
                    )
                ),
                regime_version_id=regime_version_id,
                episode_version_id=episode_version_id,
                degraded_mode=self._structured_log_degraded_mode(stage, artifact),
                timestamp=now or max(research_snapshot.as_of, execution_snapshot.as_of),
            )
            structured_logs.append(event.as_dict())

        market_context = self.data_adapter.run(research_snapshot, execution_snapshot, now=now)
        record(
            "M0 Data Adapter Layer",
            "Standardized research and execution snapshots with explicit basis handling.",
            market_context,
        )
        valuation_output = self.valuation_engine.run(market_context)
        record(
            "Stage 2 Valuation Mainline",
            "Derived rates-relative fair value, band, and mispricing state from raw observables.",
            valuation_output,
        )

        event_driver_pack = self.event_driver.run(market_context)
        record(
            "M1 Driver Pack",
            "Generated front-end, spread, curve, and vol driver pack.",
            event_driver_pack,
        )

        regime_decision: RegimeDecision = self.regime_layer.run(
            market_context,
            event_driver_pack,
            valuation_output,
        )
        record(
            "M1.5 Regime Layer",
            "Evaluated the research-layer short EUR macro regime without using realtime timing data.",
            regime_decision,
            regime_version_id=regime_decision.regime_version_id,
        )

        episode_snapshot: EpisodeSnapshot = self.episode_state_machine.run(
            market_context,
            event_driver_pack,
            regime_decision,
            valuation_output,
            previous_state=previous_state,
        )
        record(
            "M2 Episode State Machine",
            "Updated the current tradable episode under the active regime.",
            episode_snapshot,
            regime_version_id=episode_snapshot.episode_parent_regime_id,
            episode_version_id=episode_snapshot.episode_version_id,
        )

        watchlist_item = self.watchlist_engine.run(
            market_context,
            event_driver_pack,
            regime_decision,
            episode_snapshot,
            valuation_output,
        )
        record(
            "M3 Mispricing & Watchlist Engine",
            "Mapped regime-aware and episode-aware driver alignment into a mispricing window watchlist.",
            watchlist_item,
            regime_version_id=regime_decision.regime_version_id,
            episode_version_id=episode_snapshot.episode_version_id,
        )

        research_risk_template = self.research_risk_engine.run(
            market_context,
            watchlist_item,
            regime_decision,
            episode_snapshot,
            valuation_output,
        )
        record(
            "M4 Research Risk Template",
            "Prepared research-layer entry zone and invalidation surfaces from regime and episode outputs.",
            research_risk_template,
            regime_version_id=regime_decision.regime_version_id,
            episode_version_id=episode_snapshot.episode_version_id,
        )

        gatekeeping_decision = self.gatekeeping_engine.run(
            market_context,
            regime_decision,
            episode_snapshot,
            watchlist_item,
            research_risk_template,
            valuation_output,
        )
        record(
            "M5 Final Gatekeeping Engine",
            "Applied timing gate rule table to realtime execution data.",
            gatekeeping_decision,
            regime_version_id=regime_decision.regime_version_id,
            episode_version_id=episode_snapshot.episode_version_id,
        )

        def finalize(
            *,
            status: WorkflowStatus,
            gate_approval_final: GateApproval | None,
            execution_risk_ticket_final: ExecutionRiskTicket | None,
            ticket_approval_final: TicketApproval | None,
            applied_actions: tuple[str, ...] = (),
            illegal_action_attempts: tuple[str, ...] = (),
            transition_trace: tuple[str, ...] = (),
            rejection_reason: str | None = None,
        ) -> WorkflowResult:
            workflow_contract = self._build_workflow_contract(
                status=status,
                applied_actions=applied_actions,
                illegal_action_attempts=illegal_action_attempts,
                transition_trace=transition_trace,
                rejection_reason=rejection_reason,
            )
            record(
                "Workflow Approval Binding",
                "Resolved workflow approval-state legality and resulting status.",
                workflow_contract,
                regime_version_id=(
                    execution_risk_ticket_final.parent_regime_id
                    if execution_risk_ticket_final is not None
                    else regime_decision.regime_version_id
                ),
                episode_version_id=(
                    execution_risk_ticket_final.episode_version_id
                    if execution_risk_ticket_final is not None
                    else episode_snapshot.episode_version_id
                ),
            )
            return WorkflowResult(
                status=status,
                market_context=market_context,
                valuation_output=valuation_output,
                event_driver_pack=event_driver_pack,
                regime_decision=regime_decision,
                episode_snapshot=episode_snapshot,
                watchlist_item=watchlist_item,
                research_risk_template=research_risk_template,
                gatekeeping_decision=gatekeeping_decision,
                gate_approval=gate_approval_final,
                execution_risk_ticket=execution_risk_ticket_final,
                ticket_approval=ticket_approval_final,
                workflow_contract=workflow_contract,
                structured_logs=tuple(structured_logs),
                audit_trail=tuple(audit_trail),
                stage_snapshots=stage_snapshots,
            )

        if gate_approval is None:
            illegal_action_attempts = ()
            transition_trace = ("entered:waiting_gate_approval",)
            if ticket_approval is not None:
                illegal_action_attempts = (
                    f"{self._ticket_action_name(ticket_approval.action)}_outside_waiting_ticket_approval",
                )
                transition_trace += (
                    "waiting_gate_approval --illegal ticket action--> waiting_gate_approval",
                )
            return finalize(
                status=WorkflowStatus.WAITING_GATE_APPROVAL,
                gate_approval_final=None,
                execution_risk_ticket_final=None,
                ticket_approval_final=None,
                illegal_action_attempts=illegal_action_attempts,
                transition_trace=transition_trace,
            )

        record(
            "Gate Approval",
            "Applied manual gate approval.",
            gate_approval,
            regime_version_id=regime_decision.regime_version_id,
            episode_version_id=episode_snapshot.episode_version_id,
        )
        gate_action_name = self._gate_action_name(gate_approval.action)
        if gate_approval.action == GateApprovalAction.REJECT:
            illegal_action_attempts = ()
            transition_trace = (
                "entered:waiting_gate_approval",
                "waiting_gate_approval --gate_reject--> rejected",
            )
            if ticket_approval is not None:
                illegal_action_attempts = (
                    f"{self._ticket_action_name(ticket_approval.action)}_outside_waiting_ticket_approval",
                )
                transition_trace += ("rejected --illegal ticket action--> rejected",)
            return finalize(
                status=WorkflowStatus.REJECTED,
                gate_approval_final=gate_approval,
                execution_risk_ticket_final=None,
                ticket_approval_final=None,
                applied_actions=(gate_action_name,),
                illegal_action_attempts=illegal_action_attempts,
                transition_trace=transition_trace,
                rejection_reason="gate_rejected",
            )
        if gatekeeping_decision.overall_gate == GateColor.RED:
            illegal_action_attempts = (f"{gate_action_name}_blocked_by_red_gate",)
            transition_trace = (
                "entered:waiting_gate_approval",
                "waiting_gate_approval --illegal red-gate approval action--> rejected",
            )
            if ticket_approval is not None:
                illegal_action_attempts += (
                    f"{self._ticket_action_name(ticket_approval.action)}_outside_waiting_ticket_approval",
                )
                transition_trace += ("rejected --illegal ticket action--> rejected",)
            return finalize(
                status=WorkflowStatus.REJECTED,
                gate_approval_final=None,
                execution_risk_ticket_final=None,
                ticket_approval_final=None,
                illegal_action_attempts=illegal_action_attempts,
                transition_trace=transition_trace,
                rejection_reason="upstream_red_gate_blocks_gate_progression",
            )

        approved_tier = self._resolve_approved_tier(
            gatekeeping_decision=gatekeeping_decision,
            gate_approval=gate_approval,
        )
        if approved_tier == SuggestedTier.NONE:
            illegal_action_attempts = ()
            transition_trace = (
                "entered:waiting_gate_approval",
                f"waiting_gate_approval --{gate_action_name}--> rejected",
            )
            if ticket_approval is not None:
                illegal_action_attempts = (
                    f"{self._ticket_action_name(ticket_approval.action)}_outside_waiting_ticket_approval",
                )
                transition_trace += ("rejected --illegal ticket action--> rejected",)
            return finalize(
                status=WorkflowStatus.REJECTED,
                gate_approval_final=gate_approval,
                execution_risk_ticket_final=None,
                ticket_approval_final=None,
                applied_actions=(gate_action_name,),
                illegal_action_attempts=illegal_action_attempts,
                transition_trace=transition_trace,
                rejection_reason="approved_tier_none_after_gate_action",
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
            regime_version_id=execution_risk_ticket.parent_regime_id,
            episode_version_id=execution_risk_ticket.episode_version_id,
        )

        if ticket_approval is None:
            return finalize(
                status=WorkflowStatus.WAITING_TICKET_APPROVAL,
                gate_approval_final=gate_approval,
                execution_risk_ticket_final=execution_risk_ticket,
                ticket_approval_final=None,
                applied_actions=(gate_action_name,),
                transition_trace=(
                    "entered:waiting_gate_approval",
                    f"waiting_gate_approval --{gate_action_name}--> waiting_ticket_approval",
                ),
            )

        record(
            "Ticket Approval",
            "Applied manual ticket approval.",
            ticket_approval,
            regime_version_id=execution_risk_ticket.parent_regime_id,
            episode_version_id=execution_risk_ticket.episode_version_id,
        )
        ticket_action_name = self._ticket_action_name(ticket_approval.action)
        if ticket_approval.action == TicketApprovalAction.REJECT:
            execution_risk_ticket = replace(execution_risk_ticket, status=TicketStatus.REJECTED)
            status = WorkflowStatus.REJECTED
            rejection_reason = "ticket_rejected"
        else:
            execution_risk_ticket = replace(execution_risk_ticket, status=TicketStatus.APPROVED)
            status = WorkflowStatus.READY_FOR_EXECUTION
            rejection_reason = None

        record(
            "Ticket Status",
            "Updated the execution ticket status after manual ticket approval.",
            execution_risk_ticket,
            regime_version_id=execution_risk_ticket.parent_regime_id,
            episode_version_id=execution_risk_ticket.episode_version_id,
        )

        return finalize(
            status=status,
            gate_approval_final=gate_approval,
            execution_risk_ticket_final=execution_risk_ticket,
            ticket_approval_final=ticket_approval,
            applied_actions=(gate_action_name, ticket_action_name),
            transition_trace=(
                "entered:waiting_gate_approval",
                f"waiting_gate_approval --{gate_action_name}--> waiting_ticket_approval",
                f"waiting_ticket_approval --{ticket_action_name}--> {status.value}",
            ),
            rejection_reason=rejection_reason,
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

    def _build_workflow_contract(
        self,
        *,
        status: WorkflowStatus,
        applied_actions: tuple[str, ...],
        illegal_action_attempts: tuple[str, ...],
        transition_trace: tuple[str, ...],
        rejection_reason: str | None,
    ) -> WorkflowBindingContract:
        return WorkflowBindingContract(
            contract_version="workflow.v1",
            workflow_owner="short_eur_workflow_engine",
            current_state=status,
            next_legal_actions=self._workflow_legal_actions_for(status),
            legal_action_matrix=_WORKFLOW_ACTION_MATRIX,
            applied_actions=applied_actions,
            illegal_action_attempts=illegal_action_attempts,
            transition_trace=transition_trace,
            rejection_reason=rejection_reason,
            legacy_fields_retained=(
                "status",
                "gate_approval",
                "ticket_approval",
                "execution_risk_ticket.status",
            ),
        )

    @staticmethod
    def _workflow_legal_actions_for(status: WorkflowStatus) -> tuple[str, ...]:
        for state_name, legal_actions in _WORKFLOW_ACTION_MATRIX:
            if state_name == status.value:
                return legal_actions
        return ()

    @staticmethod
    def _gate_action_name(action: GateApprovalAction) -> str:
        return f"gate_{action.value}"

    @staticmethod
    def _ticket_action_name(action: TicketApprovalAction) -> str:
        return f"ticket_{action.value}"

    @staticmethod
    def _structured_log_source_tag(stage: str, artifact: object) -> str:
        if stage == "M0 Data Adapter Layer":
            return "LSEG+IBKR"
        if stage in {"Gate Approval", "Ticket Approval", "Workflow Approval Binding"}:
            return "workflow"
        if stage == "Ticket Status":
            return "ticket_status"
        if hasattr(artifact, "source_tag"):
            source_tag = getattr(artifact, "source_tag")
            return str(source_tag.value if hasattr(source_tag, "value") else source_tag)
        return "derived"

    def _structured_log_payload(
        self,
        *,
        stage: str,
        artifact: object,
    ) -> dict[str, object]:
        if stage == "M0 Data Adapter Layer":
            context = artifact
            integrity_contract = context.integrity_contract
            m0_contract = context.m0_contract
            contract_surface = integrity_contract if integrity_contract is not None else m0_contract
            metadata_context = context.metadata_context
            provider_diagnostics = (
                {}
                if metadata_context is None
                else metadata_context.provider_diagnostics
            )
            quote_fallback_classification = provider_diagnostics.get(
                "quote_fallback_policy_classification",
                "not_applied",
            )
            fallback_state = (
                "none"
                if not context.execution_snapshot.fallback_applied
                else f"quote_fallback_{quote_fallback_classification}"
            )
            return {
                "canonical_surface": "integrity_contract",
                "canonical_contract_version": (
                    None
                    if contract_surface is None
                    else contract_surface.contract_version
                ),
                "canonical_path_used": integrity_contract is not None,
                "compatibility_surfaces": (
                    "m0_contract",
                    "signal_exec_basis",
                    "basis_deviation_flag",
                    "research_stale",
                    "execution_stale",
                    "snapshot_assembly_log",
                ),
                "compatibility_mapping_visible": True,
                "fallback_state": fallback_state,
                "availability_status": None if contract_surface is None else contract_surface.admission_status,
                "freshness_status": None if contract_surface is None else contract_surface.freshness_status,
                "legality_state": None if contract_surface is None else contract_surface.blocker_status,
                "reason_codes": ()
                if contract_surface is None or contract_surface.blocker_code is None
                else (contract_surface.blocker_code,),
                "anomaly_flags": (
                    ()
                    if quote_fallback_classification != "degraded_metadata_only"
                    else ("execution_quote_fallback_metadata_only",)
                ),
                "runtime_mode": context.runtime_mode,
                "metadata_context_contract_version": (
                    None if metadata_context is None else metadata_context.contract_version
                ),
                "metadata_context_present": metadata_context is not None,
                "metadata_warnings_count": (
                    0 if metadata_context is None else len(metadata_context.provider_warnings)
                ),
                "metadata_fallback_annotations_count": (
                    0 if metadata_context is None else len(metadata_context.fallback_annotations)
                ),
                "bridge_posture_frozen": metadata_context is not None and bool(metadata_context.bridge_posture),
                "source_trace": {
                    "research_source_tag": provider_diagnostics.get(
                        "research_source_tag",
                        context.research_snapshot.source_tag,
                    ),
                    "execution_source_tag": provider_diagnostics.get(
                        "execution_source_tag",
                        context.execution_snapshot.source_tag,
                    ),
                    "quote_reference_type": provider_diagnostics.get(
                        "quote_reference_type",
                        context.execution_snapshot.quote_reference_type,
                    ),
                    "execution_contract_status": provider_diagnostics.get(
                        "execution_contract_status",
                        context.execution_snapshot.execution_contract_status,
                    ),
                    "quote_fallback_policy_scope": provider_diagnostics.get(
                        "quote_fallback_policy_scope",
                    ),
                    "quote_fallback_policy_classification": quote_fallback_classification,
                    "quote_fallback_canonical_execution_allowed": provider_diagnostics.get(
                        "quote_fallback_canonical_execution_allowed",
                    ),
                },
            }
        if stage == "M1 Driver Pack":
            evidence = artifact.evidence_contract
            return {
                "canonical_surface": "evidence_contract",
                "canonical_contract_version": None if evidence is None else evidence.contract_version,
                "canonical_path_used": evidence is not None,
                "compatibility_surfaces": () if evidence is None else evidence.legacy_semantic_leakage_fields,
                "compatibility_mapping_visible": evidence is not None and bool(evidence.legacy_semantic_leakage_fields),
                "fallback_state": "none",
                "availability_status": "derived",
                "freshness_status": None,
                "legality_state": None,
                "reason_codes": ()
                if evidence is None
                else (*evidence.support_signals, *evidence.weakness_signals, *evidence.uncertainty_flags),
                "anomaly_flags": (),
                "aggregate_evidence_strength": None if evidence is None else evidence.aggregate_evidence_strength,
            }
        if stage == "Stage 2 Valuation Mainline":
            return {
                "canonical_surface": "rates_relative_fair_value_output",
                "canonical_contract_version": artifact.contract_version,
                "canonical_path_used": artifact.availability_status == "derived",
                "compatibility_surfaces": ("valuation_context_sidecar",),
                "compatibility_mapping_visible": artifact.fallback_applied,
                "fallback_state": "compatibility_sidecar_fallback" if artifact.fallback_applied else "none",
                "availability_status": artifact.availability_status,
                "freshness_status": artifact.freshness_status,
                "legality_state": None,
                "reason_codes": tuple(
                    code
                    for code in (
                        artifact.mispricing_state,
                        artifact.fallback_reason,
                    )
                    if code is not None
                ),
                "anomaly_flags": (),
                "model_version": artifact.model_version,
                "model_confidence": artifact.model_confidence,
                "feature_snapshot": artifact.feature_snapshot,
                "coefficient_snapshot": artifact.coefficient_snapshot,
            }
        if stage == "M1.5 Regime Layer":
            decision = artifact.decision_contract
            return {
                "canonical_surface": "decision_contract",
                "canonical_contract_version": None if decision is None else decision.contract_version,
                "canonical_path_used": decision is not None,
                "compatibility_surfaces": () if decision is None else decision.legacy_presentation_fields,
                "compatibility_mapping_visible": decision is not None and bool(decision.legacy_presentation_fields),
                "fallback_state": (
                    "regime_layer_disabled_fallback"
                    if decision is not None and "regime_layer_disabled_fallback" in decision.insufficiency_flags
                    else "none"
                ),
                "availability_status": artifact.regime_state.value,
                "freshness_status": None,
                "legality_state": None,
                "reason_codes": ()
                if decision is None
                else (*decision.ambiguity_flags, *decision.insufficiency_flags, *decision.conflict_flags),
                "anomaly_flags": (),
                "decision_owner": None if decision is None else decision.decision_owner,
            }
        if stage == "M2 Episode State Machine":
            return {
                "canonical_surface": "episode_snapshot",
                "canonical_contract_version": "m2.v1",
                "canonical_path_used": True,
                "compatibility_surfaces": (
                    "thesis_snapshot",
                    "thesis_state",
                    "thesis_status",
                    "thesis_version_id",
                    "thesis_expiry_hint",
                ),
                "compatibility_mapping_visible": True,
                "fallback_state": "reseed" if artifact.episode_reseed_eligible else "none",
                "availability_status": artifact.episode_state.value,
                "freshness_status": None,
                "legality_state": "legal" if artifact.transition_legal else "blocked",
                "reason_codes": tuple(
                    code
                    for code in (
                        artifact.transition_rule_applied,
                        artifact.episode_reseed_reason,
                    )
                    if code is not None
                ),
                "anomaly_flags": (),
                "ticketable_state": artifact.ticketable_state,
                "reseed_eligible": artifact.episode_reseed_eligible,
                "downstream_permission": (
                    None
                    if artifact.downstream_permission is None
                    else {
                        "observable": artifact.downstream_permission.observable,
                        "draftable": artifact.downstream_permission.draftable,
                        "ticketable": artifact.downstream_permission.ticketable,
                    }
                ),
            }
        if stage == "M3 Mispricing & Watchlist Engine":
            proxy = artifact.tactical_fair_value_proxy
            setup_contract = artifact.setup_contract
            return {
                "canonical_surface": "setup_qualification_contract",
                "canonical_contract_version": None if setup_contract is None else setup_contract.contract_version,
                "canonical_path_used": setup_contract is not None,
                "compatibility_surfaces": ("tactical_fair_value_proxy", "fair_value_proxy", "entry_reference_zone_research"),
                "compatibility_mapping_visible": True,
                "fallback_state": (
                    "legacy_fallback"
                    if proxy is not None and proxy.fallback_triggered
                    else "unavailable"
                    if proxy is not None and proxy.proxy_value is None
                    else "none"
                ),
                "availability_status": None if setup_contract is None else setup_contract.setup_state,
                "freshness_status": None if proxy is None else proxy.freshness_status,
                "legality_state": None if setup_contract is None else ("blocked" if setup_contract.qualification_blockers else "progressible"),
                "reason_codes": tuple(
                    code
                    for code in (
                        None if setup_contract is None else setup_contract.alignment_blocker,
                        None if setup_contract is None else setup_contract.alignment_downgrade,
                        artifact.window_generation_reason,
                        artifact.window_decay_reason,
                    )
                    if code is not None
                ),
                "anomaly_flags": () if setup_contract is None else setup_contract.qualification_blockers,
                "valuation_mode": None if proxy is None else proxy.valuation_mode,
                "source_reference": None if proxy is None else proxy.source_reference,
                "watchlist_status": artifact.watchlist_status.value,
                "setup_tier": None if setup_contract is None else setup_contract.setup_tier,
                "mispricing_significance": None if setup_contract is None else setup_contract.mispricing_significance,
                "compatibility_mappings": {
                    "fair_value_proxy_matches_proxy_value": (
                        proxy is not None and artifact.fair_value_proxy == proxy.proxy_value
                    ),
                },
            }
        if stage == "M4 Research Risk Template":
            zone = artifact.execution_reference_zone
            risk_template = artifact.risk_template_contract
            return {
                "canonical_surface": "risk_template_contract",
                "canonical_contract_version": None if risk_template is None else risk_template.contract_version,
                "canonical_path_used": risk_template is not None,
                "compatibility_surfaces": ("execution_reference_zone", "research_entry_zone"),
                "compatibility_mapping_visible": True,
                "fallback_state": (
                    "compatibility_mapped"
                    if zone is not None and zone.legacy_mapping_applied
                    else "missing"
                    if zone is None
                    else "none"
                ),
                "availability_status": None if risk_template is None else risk_template.template_quality_state,
                "freshness_status": None if zone is None else zone.freshness_status,
                "legality_state": "valid" if artifact.is_valid else "invalid",
                "reason_codes": tuple(
                    code
                    for code in (
                        zone.derivation_mode if zone is not None else None,
                        artifact.draft_confidence,
                        None if risk_template is None else risk_template.expected_reversion_path,
                    )
                    if code is not None
                ),
                "anomaly_flags": () if risk_template is None else risk_template.template_missing_fields,
                "source_reference": None if zone is None else zone.source_reference,
                "template_missing_fields": () if risk_template is None else risk_template.template_missing_fields,
                "compatibility_mappings": {
                    "research_entry_zone_matches_zone_bounds": (
                        zone is not None and artifact.research_entry_zone == zone.zone_bounds
                    ),
                },
            }
        if stage == "M5 Final Gatekeeping Engine":
            decision = artifact.decision_contract
            return {
                "canonical_surface": "gate_decision_contract",
                "canonical_contract_version": None if decision is None else decision.contract_version,
                "canonical_path_used": decision is not None,
                "compatibility_surfaces": () if decision is None else decision.legacy_fields_retained,
                "compatibility_mapping_visible": decision is not None and bool(decision.legacy_fields_retained),
                "fallback_state": "none",
                "availability_status": artifact.overall_gate.value,
                "freshness_status": None,
                "legality_state": "blocked" if artifact.overall_gate == GateColor.RED else "progressible",
                "reason_codes": ()
                if decision is None
                else (*decision.blocker_reasons, *decision.downgrade_reasons, *decision.informational_annotations),
                "anomaly_flags": () if decision is None else decision.anomaly_flags,
                "precedence_trace": () if decision is None else decision.precedence_trace,
                "approval_recommendation": None if decision is None else decision.approval_recommendation,
                "gate_confidence": None if decision is None else decision.gate_confidence,
            }
        if stage == "Gate Approval":
            return {
                "canonical_surface": "gate_approval_action",
                "canonical_contract_version": "workflow.v1",
                "canonical_path_used": True,
                "compatibility_surfaces": (),
                "compatibility_mapping_visible": False,
                "fallback_state": "none",
                "availability_status": "present",
                "freshness_status": None,
                "legality_state": "delegated_to_workflow_binding",
                "reason_codes": (self._gate_action_name(artifact.action),),
                "anomaly_flags": (),
                "approved_tier": None if artifact.approved_tier is None else artifact.approved_tier.value,
            }
        if stage == "M6 Execution Risk Ticket":
            admission = artifact.admission_contract
            ticketability = artifact.ticketability_contract
            return {
                "canonical_surface": "ticketability_contract",
                "canonical_contract_version": None if ticketability is None else ticketability.contract_version,
                "canonical_path_used": ticketability is not None,
                "compatibility_surfaces": () if admission is None else ("admission_contract", *admission.legacy_fields_retained),
                "compatibility_mapping_visible": True,
                "fallback_state": "none",
                "availability_status": None if ticketability is None else ("ticketable" if ticketability.ticketable_state else "not_ticketable"),
                "freshness_status": None,
                "legality_state": "admissible" if admission is not None and admission.admission_eligible else "non_admissible",
                "reason_codes": ()
                if ticketability is None
                else (*ticketability.draft_blockers, *ticketability.ticket_blockers),
                "anomaly_flags": (),
                "pending_approval_formalized": None if admission is None else admission.pending_approval_formalized,
                "next_legal_actions": () if admission is None else admission.next_legal_actions,
                "ticket_status": artifact.status.value,
                "approval_handoff_state": None if ticketability is None else ticketability.approval_handoff_state,
            }
        if stage == "Ticket Approval":
            return {
                "canonical_surface": "ticket_approval_action",
                "canonical_contract_version": "workflow.v1",
                "canonical_path_used": True,
                "compatibility_surfaces": (),
                "compatibility_mapping_visible": False,
                "fallback_state": "none",
                "availability_status": "present",
                "freshness_status": None,
                "legality_state": "delegated_to_workflow_binding",
                "reason_codes": (self._ticket_action_name(artifact.action),),
                "anomaly_flags": (),
            }
        if stage == "Ticket Status":
            return {
                "canonical_surface": "execution_risk_ticket.status",
                "canonical_contract_version": "m6.v1",
                "canonical_path_used": True,
                "compatibility_surfaces": ("execution_risk_ticket.status",),
                "compatibility_mapping_visible": True,
                "fallback_state": "pending_approval"
                if artifact.status == TicketStatus.PENDING_APPROVAL
                else "none",
                "availability_status": artifact.status.value,
                "freshness_status": None,
                "legality_state": "approved" if artifact.status == TicketStatus.APPROVED else "rejected" if artifact.status == TicketStatus.REJECTED else "pending",
                "reason_codes": (),
                "anomaly_flags": (),
                "ticket_status": artifact.status.value,
            }
        if stage == "Workflow Approval Binding":
            return {
                "canonical_surface": "workflow_contract",
                "canonical_contract_version": artifact.contract_version,
                "canonical_path_used": True,
                "compatibility_surfaces": artifact.legacy_fields_retained,
                "compatibility_mapping_visible": bool(artifact.legacy_fields_retained),
                "fallback_state": "none",
                "availability_status": artifact.current_state.value,
                "freshness_status": None,
                "legality_state": "illegal_attempt_present" if artifact.illegal_action_attempts else "legal",
                "reason_codes": tuple(
                    code
                    for code in (
                        *artifact.applied_actions,
                        *artifact.illegal_action_attempts,
                        artifact.rejection_reason,
                    )
                    if code is not None
                ),
                "anomaly_flags": artifact.illegal_action_attempts,
                "next_legal_actions": artifact.next_legal_actions,
                "transition_trace": artifact.transition_trace,
            }
        return {
            "canonical_surface": stage,
            "canonical_contract_version": None,
            "canonical_path_used": True,
            "compatibility_surfaces": (),
            "compatibility_mapping_visible": False,
            "fallback_state": "none",
            "availability_status": "recorded",
            "freshness_status": None,
            "legality_state": None,
            "reason_codes": (),
            "anomaly_flags": (),
        }

    def _structured_log_degraded_mode(self, stage: str, artifact: object) -> str | None:
        payload = self._structured_log_payload(stage=stage, artifact=artifact)
        if payload["fallback_state"] not in {"none", None}:
            return str(payload["fallback_state"])
        if payload["legality_state"] in {"blocked", "non_admissible", "illegal_attempt_present"}:
            return str(payload["legality_state"])
        if payload["reason_codes"]:
            if stage in {"M1 Driver Pack", "M1.5 Regime Layer"}:
                return "advisory"
        return None
