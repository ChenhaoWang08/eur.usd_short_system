from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    DivergenceState,
    EpisodeSnapshot,
    EpisodeState,
    ExecutionRiskTicket,
    GateColor,
    GatekeepingDecision,
    RegimeDecision,
    RegimeState,
    ResearchRiskTemplate,
    SignalSupport,
    SuggestedTier,
    TicketabilityContract,
    TicketAdmissionContract,
    TicketStatus,
)

_MINIMUM_ADMISSION_SET = (
    "gate_not_red",
    "approved_tier_available",
    "execution_symbol_present",
    "contract_not_too_close",
    "valid_research_draft",
    "positive_risk_budget",
    "regime_not_invalid",
    "episode_invalidation_present",
    "regime_invalidation_present",
    "ticketable_episode_state",
    "deviation_not_large",
    "research_entry_zone_present",
    "canonical_execution_reference_available",
)


class ExecutionRiskTicketEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        gatekeeping_decision: GatekeepingDecision,
        approved_tier: SuggestedTier,
        research_risk_template: ResearchRiskTemplate,
    ) -> ExecutionRiskTicket:
        execution = context.execution_snapshot
        admission_contract = self.evaluate_admission(
            context=context,
            regime_decision=regime_decision,
            gatekeeping_decision=gatekeeping_decision,
            approved_tier=approved_tier,
            research_risk_template=research_risk_template,
            episode_snapshot=episode_snapshot,
        )
        self._validate_preconditions(admission_contract)

        position_tier = approved_tier
        if (
            position_tier == SuggestedTier.HALF
            and gatekeeping_decision.deviation_state == DivergenceState.MEDIUM
        ):
            position_tier = SuggestedTier.STARTER

        entry_zone_final = self._entry_zone_final(
            execution=execution,
            research_entry_zone=research_risk_template.research_entry_zone,
            position_tier=position_tier,
            deviation_state=gatekeeping_decision.deviation_state,
        )
        hard_stop_final = self._hard_stop_final(
            context=context,
            research_risk_template=research_risk_template,
            position_tier=position_tier,
            trend_support_state=gatekeeping_decision.trend_support_state,
            entry_zone_final=entry_zone_final,
        )
        soft_target_final = round(
            (research_risk_template.research_soft_target or execution.last) + context.signal_exec_basis,
            6,
        )
        starter_size_hint = self._starter_size_hint(position_tier)
        price_invalidation = self._price_invalidation(position_tier)
        episode_invalidation = research_risk_template.episode_invalidation or ""
        regime_invalidation = research_risk_template.regime_invalidation or ""
        time_stop = self._time_stop(episode_snapshot.episode_state)
        roll_attention_flag = execution.days_to_expiry <= self.config.expiry_near_days
        contract_continuity_note = self._contract_continuity_note(execution.days_to_expiry)
        trade_ticket_final = self._trade_ticket_final(
            execution_symbol=execution.front_contract,
            parent_regime_id=regime_decision.regime_version_id,
            episode_version_id=episode_snapshot.episode_version_id,
            position_tier=position_tier,
            entry_zone_final=entry_zone_final,
            hard_stop_final=hard_stop_final,
            soft_target_final=soft_target_final,
            price_invalidation=price_invalidation,
            episode_invalidation=episode_invalidation,
            regime_invalidation=regime_invalidation,
            time_stop=time_stop,
            contract_continuity_note=contract_continuity_note,
            roll_attention_flag=roll_attention_flag,
        )
        ticket_payload = {
            "underlying": execution.front_contract,
            "execution_object": "EUR futures front contract",
            "direction": "short_eur",
            "entry_reference_zone": entry_zone_final,
            "invalidation": {
                "hard_stop_final": hard_stop_final,
                "price_invalidation": price_invalidation,
                "episode_invalidation": episode_invalidation,
                "regime_invalidation": regime_invalidation,
            },
            "target": soft_target_final,
            "sizing_placeholder": starter_size_hint,
            "risk_placeholder": f"risk_budget_usd={self.config.risk_budget_usd}",
            "validity_window": research_risk_template.ticket_validity_window,
            "provenance": {
                "parent_regime_id": regime_decision.regime_version_id,
                "episode_version_id": episode_snapshot.episode_version_id,
                "gate_state": gatekeeping_decision.overall_gate.value,
                "admission_outcome": admission_contract.admission_outcome,
            },
            "current_gate_state": gatekeeping_decision.overall_gate.value,
        }
        ticketability_contract = self._build_ticketability_contract(
            context=context,
            regime_decision=regime_decision,
            episode_snapshot=episode_snapshot,
            gatekeeping_decision=gatekeeping_decision,
            research_risk_template=research_risk_template,
            approved_tier=approved_tier,
            admission_contract=admission_contract,
            ticket_payload=ticket_payload,
        )

        return ExecutionRiskTicket(
            execution_symbol=execution.front_contract,
            parent_regime_id=regime_decision.regime_version_id,
            episode_version_id=episode_snapshot.episode_version_id,
            entry_zone_final=entry_zone_final,
            hard_stop_final=hard_stop_final,
            soft_target_final=soft_target_final,
            position_tier=position_tier,
            starter_size_hint=starter_size_hint,
            price_invalidation=price_invalidation,
            episode_invalidation=episode_invalidation,
            regime_invalidation=regime_invalidation,
            time_stop=time_stop,
            contract_continuity_note=contract_continuity_note,
            roll_attention_flag=roll_attention_flag,
            reentry_allowed_after_exhaustion=episode_snapshot.episode_reseed_eligible,
            trade_ticket_final=trade_ticket_final,
            gate_color=gatekeeping_decision.overall_gate,
            status=TicketStatus.PENDING_APPROVAL,
            admission_contract=admission_contract,
            ticketability_contract=ticketability_contract,
            deviation_state=gatekeeping_decision.deviation_state,
            trend_support_state=gatekeeping_decision.trend_support_state,
            notes=(
                "Ticket is generated for manual execution only.",
                f"Signal-execution basis used={context.signal_exec_basis:.5f}.",
            ),
        )

    def evaluate_admission(
        self,
        *,
        context: CanonicalMarketContext,
        regime_decision: RegimeDecision,
        gatekeeping_decision: GatekeepingDecision,
        approved_tier: SuggestedTier,
        research_risk_template: ResearchRiskTemplate,
        episode_snapshot: EpisodeSnapshot,
    ) -> TicketAdmissionContract:
        execution = context.execution_snapshot
        satisfied_conditions: list[str] = []
        non_admissible_reasons: list[str] = []

        if gatekeeping_decision.overall_gate != GateColor.RED:
            satisfied_conditions.append("gate_not_red")
        else:
            non_admissible_reasons.append("overall_gate_red")

        if approved_tier != SuggestedTier.NONE:
            satisfied_conditions.append("approved_tier_available")
        else:
            non_admissible_reasons.append("approved_tier_none")

        if execution.front_contract:
            satisfied_conditions.append("execution_symbol_present")
        else:
            non_admissible_reasons.append("missing_execution_symbol")

        if execution.days_to_expiry is None:
            non_admissible_reasons.append("missing_days_to_expiry")
        elif execution.days_to_expiry <= self.config.expiry_too_close_days:
            non_admissible_reasons.append("contract_too_close")
        else:
            satisfied_conditions.append("contract_not_too_close")

        if research_risk_template.is_valid:
            satisfied_conditions.append("valid_research_draft")
        else:
            non_admissible_reasons.append("research_draft_invalid")

        if self.config.risk_budget_usd > 0:
            satisfied_conditions.append("positive_risk_budget")
        else:
            non_admissible_reasons.append("non_positive_risk_budget")

        if not (self.config.enable_regime_layer and regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID):
            satisfied_conditions.append("regime_not_invalid")
        else:
            non_admissible_reasons.append("regime_invalid")

        if research_risk_template.episode_invalidation:
            satisfied_conditions.append("episode_invalidation_present")
        else:
            non_admissible_reasons.append("missing_episode_invalidation")

        if research_risk_template.regime_invalidation:
            satisfied_conditions.append("regime_invalidation_present")
        else:
            non_admissible_reasons.append("missing_regime_invalidation")

        if episode_snapshot.episode_state in {
            EpisodeState.MISPRICING_WINDOW,
            EpisodeState.REPRICING_CONFIRMATION,
        }:
            satisfied_conditions.append("ticketable_episode_state")
        else:
            non_admissible_reasons.append("episode_not_ticketable")

        if gatekeeping_decision.deviation_state != DivergenceState.LARGE:
            satisfied_conditions.append("deviation_not_large")
        else:
            non_admissible_reasons.append("large_live_vs_research_deviation")

        if research_risk_template.research_entry_zone is not None:
            satisfied_conditions.append("research_entry_zone_present")
        else:
            non_admissible_reasons.append("missing_research_entry_zone")

        quote_reference_allowed = True
        if context.m0_contract is not None:
            quote_reference_allowed = bool(
                context.m0_contract.provenance.get(
                    "quote_fallback_canonical_execution_allowed",
                    True,
                )
            )
        if quote_reference_allowed:
            satisfied_conditions.append("canonical_execution_reference_available")
        else:
            non_admissible_reasons.append("execution_reference_not_canonical")

        admission_eligible = not non_admissible_reasons
        return TicketAdmissionContract(
            contract_version="m6.v1",
            admission_owner="m6_execution_risk_ticket",
            admission_eligible=admission_eligible,
            admission_outcome=(
                "admitted_pending_approval"
                if admission_eligible
                else "non_admissible"
            ),
            minimum_admission_set=_MINIMUM_ADMISSION_SET,
            satisfied_conditions=tuple(satisfied_conditions),
            non_admissible_reasons=tuple(non_admissible_reasons),
            upstream_gate_color=gatekeeping_decision.overall_gate,
            upstream_suggested_tier=gatekeeping_decision.suggested_tier,
            pending_approval_formalized=True,
            pending_approval_semantics=(
                "Ticket exists, passed system admission, is non-terminal, and awaits manual ticket approval."
                if admission_eligible
                else None
            ),
            next_legal_actions=("ticket_approve", "ticket_reject") if admission_eligible else (),
            legacy_fields_retained=(
                "status",
                "gate_color",
                "deviation_state",
                "trend_support_state",
            ),
        )

    def _validate_preconditions(
        self,
        admission_contract: TicketAdmissionContract,
    ) -> None:
        if admission_contract.admission_eligible:
            return
        raise ValueError(
            "M6 admission denied: " + ",".join(admission_contract.non_admissible_reasons)
        )

    def _build_ticketability_contract(
        self,
        *,
        context: CanonicalMarketContext,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        gatekeeping_decision: GatekeepingDecision,
        research_risk_template: ResearchRiskTemplate,
        approved_tier: SuggestedTier,
        admission_contract: TicketAdmissionContract,
        ticket_payload: dict[str, object],
    ) -> TicketabilityContract:
        draft_blockers: list[str] = []
        if approved_tier == SuggestedTier.NONE:
            draft_blockers.append("approved_tier_none")
        if research_risk_template.research_entry_zone is None:
            draft_blockers.append("missing_entry_reference_zone")
        if research_risk_template.research_soft_target is None:
            draft_blockers.append("missing_target_reference")
        if not research_risk_template.is_valid:
            draft_blockers.append("research_template_invalid")
        if episode_snapshot.episode_state not in {
            EpisodeState.MISPRICING_WINDOW,
            EpisodeState.REPRICING_CONFIRMATION,
        }:
            draft_blockers.append("episode_not_ticketable")
        if gatekeeping_decision.overall_gate == GateColor.RED:
            draft_blockers.append("gate_red")

        draftable_state = not draft_blockers
        ticket_blockers = tuple(admission_contract.non_admissible_reasons)
        ticketable_state = admission_contract.admission_eligible
        return TicketabilityContract(
            contract_version="m6_ticketability.v1",
            ticketability_owner="m6_execution_risk_ticket",
            draftable_state=draftable_state,
            ticketable_state=ticketable_state,
            draft_blockers=tuple(draft_blockers),
            ticket_blockers=ticket_blockers,
            ticket_payload=ticket_payload if ticketable_state else None,
            approval_handoff_state="waiting_ticket_approval" if ticketable_state else "not_handed_off",
            current_gate_state=gatekeeping_decision.overall_gate,
            legacy_fields_retained=(
                "admission_contract",
                "trade_ticket_final",
                "status",
            ),
        )

    def _entry_zone_final(
        self,
        *,
        execution,
        research_entry_zone: dict[str, float] | None,
        position_tier: SuggestedTier,
        deviation_state: DivergenceState,
    ) -> dict[str, float]:
        if research_entry_zone is None:
            raise ValueError("M6 requires research_entry_zone.")

        if position_tier == SuggestedTier.STARTER and deviation_state == DivergenceState.SMALL:
            low = max(research_entry_zone["low"], execution.bid - self.config.overlap_entry_buffer)
            high = min(research_entry_zone["high"], execution.ask + self.config.overlap_entry_buffer)
            if low > high:
                midpoint = execution.last
                return {
                    "low": round(midpoint - self.config.medium_deviation_entry_half_width, 6),
                    "high": round(midpoint + self.config.medium_deviation_entry_half_width, 6),
                }
            return {
                "low": round(low, 6),
                "high": round(high, 6),
            }
        if position_tier == SuggestedTier.STARTER and deviation_state == DivergenceState.MEDIUM:
            return {
                "low": round(execution.last - self.config.medium_deviation_entry_half_width, 6),
                "high": round(execution.last + self.config.medium_deviation_entry_half_width, 6),
            }
        if position_tier == SuggestedTier.HALF and deviation_state == DivergenceState.SMALL:
            overlap_low = max(research_entry_zone["low"], execution.bid - self.config.overlap_entry_buffer)
            overlap_high = min(research_entry_zone["high"], execution.ask + self.config.overlap_entry_buffer)
            if overlap_low > overlap_high:
                midpoint = execution.last
                return {
                    "low": round(midpoint - self.config.overlap_entry_buffer, 6),
                    "high": round(midpoint + self.config.overlap_entry_buffer, 6),
                }
            return {
                "low": round(overlap_low, 6),
                "high": round(overlap_high, 6),
            }
        raise ValueError("Unsupported entry-zone combination for M6.")

    def _hard_stop_final(
        self,
        *,
        context: CanonicalMarketContext,
        research_risk_template: ResearchRiskTemplate,
        position_tier: SuggestedTier,
        trend_support_state: SignalSupport,
        entry_zone_final: dict[str, float],
    ) -> float:
        mapped_research_stop = (research_risk_template.research_invalidation_price or 0.0) + context.signal_exec_basis
        execution = context.execution_snapshot
        if position_tier == SuggestedTier.STARTER and trend_support_state == SignalSupport.SUPPORT:
            return round(min(mapped_research_stop, entry_zone_final["high"] + 0.0012), 6)
        if position_tier == SuggestedTier.STARTER and trend_support_state == SignalSupport.NEUTRAL:
            return round(min(mapped_research_stop, entry_zone_final["high"] + 0.0008), 6)
        if position_tier == SuggestedTier.HALF and trend_support_state == SignalSupport.SUPPORT:
            return round(min(mapped_research_stop, execution.bar_high + self.config.overlap_entry_buffer), 6)
        raise ValueError("Unsupported hard-stop combination for M6.")

    def _starter_size_hint(self, position_tier: SuggestedTier) -> str | None:
        if position_tier == SuggestedTier.STARTER:
            return "Use minimum approved starter size under current risk budget"
        if position_tier == SuggestedTier.HALF:
            return "Use half-tier size under current risk budget"
        return None

    def _price_invalidation(self, position_tier: SuggestedTier) -> str:
        if position_tier == SuggestedTier.STARTER:
            return "Exit if execution price invalidates the starter entry thesis zone"
        return "Exit if execution price breaks the final confirmed structure supporting the short thesis"

    def _time_stop(self, episode_state: EpisodeState) -> str:
        if episode_state == EpisodeState.MISPRICING_WINDOW:
            return (
                f"Exit if repricing confirmation does not emerge within {self.config.mispricing_window_max_days} "
                "trading days."
            )
        if episode_state == EpisodeState.REPRICING_CONFIRMATION:
            return (
                f"Exit if confirmation stalls within {self.config.repricing_confirmation_max_days} trading days."
            )
        raise ValueError("M6 requires a mature episode_state for time_stop.")

    def _contract_continuity_note(self, days_to_expiry: int) -> str | None:
        if not self.config.enable_contract_continuity_note:
            return None
        if days_to_expiry <= self.config.expiry_near_days:
            return (
                "Front contract is entering the roll-attention zone. Re-run the full workflow on the next front "
                "contract before issuing a replacement ticket; do not auto-roll this ticket."
            )
        return "Front contract continuity is acceptable for the current ticket window."

    def _trade_ticket_final(
        self,
        *,
        execution_symbol: str,
        parent_regime_id: str,
        episode_version_id: str,
        position_tier: SuggestedTier,
        entry_zone_final: dict[str, float],
        hard_stop_final: float,
        soft_target_final: float,
        price_invalidation: str,
        episode_invalidation: str,
        regime_invalidation: str,
        time_stop: str,
        contract_continuity_note: str | None,
        roll_attention_flag: bool,
    ) -> str:
        lines = [
            "Section 1 - Instrument",
            f"execution_symbol: {execution_symbol}",
            f"parent_regime_id: {parent_regime_id}",
            f"episode_version_id: {episode_version_id}",
            f"position_tier: {position_tier.value}",
            "Section 2 - Entry",
            f"entry_zone_final: {entry_zone_final['low']:.6f} to {entry_zone_final['high']:.6f}",
            "Section 3 - Risk",
            f"hard_stop_final: {hard_stop_final:.6f}",
            f"price_invalidation: {price_invalidation}",
            f"episode_invalidation: {episode_invalidation}",
            f"regime_invalidation: {regime_invalidation}",
            f"time_stop: {time_stop}",
            "Section 4 - Reward",
            f"soft_target_final: {soft_target_final:.6f}",
            "Section 5 - Continuity",
            f"roll_attention_flag: {str(roll_attention_flag).lower()}",
        ]
        if contract_continuity_note:
            lines.append(f"contract_continuity_note: {contract_continuity_note}")
        return "\n".join(lines)
