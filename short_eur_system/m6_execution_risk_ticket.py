from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    DivergenceState,
    EventProximityState,
    ExecutionRiskTicket,
    GateColor,
    GatekeepingDecision,
    ResearchRiskTemplate,
    SignalSupport,
    SuggestedTier,
    ThesisSnapshot,
    ThesisState,
    TicketStatus,
)


class ExecutionRiskTicketEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        thesis_snapshot: ThesisSnapshot,
        gatekeeping_decision: GatekeepingDecision,
        approved_tier: SuggestedTier,
        research_risk_template: ResearchRiskTemplate,
    ) -> ExecutionRiskTicket:
        execution = context.execution_snapshot
        self._validate_preconditions(
            context=context,
            gatekeeping_decision=gatekeeping_decision,
            approved_tier=approved_tier,
            research_risk_template=research_risk_template,
            thesis_snapshot=thesis_snapshot,
        )

        position_tier = approved_tier
        if (
            position_tier == SuggestedTier.HALF
            and gatekeeping_decision.event_proximity_state == EventProximityState.NEAR
        ):
            position_tier = SuggestedTier.STARTER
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
        thesis_invalidation = research_risk_template.thesis_invalidation or ""
        event_invalidation = research_risk_template.event_invalidation or ""
        time_stop = self._time_stop(thesis_snapshot.thesis_state)
        event_hold_rule = self._event_hold_rule(
            gatekeeping_decision.event_proximity_state,
            position_tier,
        )
        pre_event_reduce_rule = self._pre_event_reduce_rule(
            gatekeeping_decision.event_proximity_state,
            position_tier,
        )
        post_event_add_rule = self._post_event_add_rule(position_tier)
        trade_ticket_final = self._trade_ticket_final(
            execution_symbol=execution.front_contract,
            position_tier=position_tier,
            entry_zone_final=entry_zone_final,
            hard_stop_final=hard_stop_final,
            soft_target_final=soft_target_final,
            price_invalidation=price_invalidation,
            thesis_invalidation=thesis_invalidation,
            event_invalidation=event_invalidation,
            time_stop=time_stop,
            event_hold_rule=event_hold_rule,
            pre_event_reduce_rule=pre_event_reduce_rule,
            post_event_add_rule=post_event_add_rule,
        )

        return ExecutionRiskTicket(
            execution_symbol=execution.front_contract,
            entry_zone_final=entry_zone_final,
            hard_stop_final=hard_stop_final,
            soft_target_final=soft_target_final,
            position_tier=position_tier,
            starter_size_hint=starter_size_hint,
            price_invalidation=price_invalidation,
            thesis_invalidation=thesis_invalidation,
            event_invalidation=event_invalidation,
            time_stop=time_stop,
            event_hold_rule=event_hold_rule,
            pre_event_reduce_rule=pre_event_reduce_rule,
            post_event_add_rule=post_event_add_rule,
            trade_ticket_final=trade_ticket_final,
            gate_color=gatekeeping_decision.overall_gate,
            status=TicketStatus.PENDING_APPROVAL,
            deviation_state=gatekeeping_decision.deviation_state,
            trend_support_state=gatekeeping_decision.trend_support_state,
            event_proximity_state=gatekeeping_decision.event_proximity_state,
            notes=(
                "Ticket is generated for manual execution only.",
                f"Signal-execution basis used={context.signal_exec_basis:.5f}.",
            ),
        )

    def _validate_preconditions(
        self,
        *,
        context: CanonicalMarketContext,
        gatekeeping_decision: GatekeepingDecision,
        approved_tier: SuggestedTier,
        research_risk_template: ResearchRiskTemplate,
        thesis_snapshot: ThesisSnapshot,
    ) -> None:
        execution = context.execution_snapshot
        if gatekeeping_decision.overall_gate == GateColor.RED:
            raise ValueError("M6 cannot generate a ticket when overall_gate is red.")
        if approved_tier == SuggestedTier.NONE:
            raise ValueError("M6 cannot generate a ticket without an approved position tier.")
        if not execution.front_contract:
            raise ValueError("M6 requires exec_symbol_front.")
        if execution.days_to_expiry <= self.config.expiry_too_close_days:
            raise ValueError("M6 cannot generate a ticket when the contract is too close to expiry.")
        if not research_risk_template.is_valid:
            raise ValueError("M6 requires a valid research ticket draft.")
        if self.config.risk_budget_usd <= 0:
            raise ValueError("M6 requires a positive risk budget.")
        if not research_risk_template.thesis_invalidation:
            raise ValueError("M6 requires thesis_invalidation.")
        if not research_risk_template.event_invalidation:
            raise ValueError("M6 requires event_invalidation.")
        if thesis_snapshot.thesis_state not in {
            ThesisState.MISPRICING_WINDOW,
            ThesisState.REPRICING_CONFIRMATION,
        }:
            raise ValueError("M6 only tickets MISPRICING_WINDOW or REPRICING_CONFIRMATION states.")
        if gatekeeping_decision.deviation_state == DivergenceState.LARGE:
            raise ValueError("M6 cannot ticket large live-vs-research deviation.")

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

    def _time_stop(self, thesis_state: ThesisState) -> str:
        if thesis_state == ThesisState.MISPRICING_WINDOW:
            return (
                f"Exit if repricing confirmation does not emerge within {self.config.mispricing_window_max_days} "
                "trading days."
            )
        if thesis_state == ThesisState.REPRICING_CONFIRMATION:
            return (
                f"Exit if confirmation stalls within {self.config.repricing_confirmation_max_days} trading days."
            )
        raise ValueError("M6 requires a mature thesis_state for time_stop.")

    def _event_hold_rule(
        self,
        event_proximity_state: EventProximityState,
        position_tier: SuggestedTier,
    ) -> str:
        if event_proximity_state == EventProximityState.FAR and position_tier == SuggestedTier.STARTER:
            return "Holding allowed under normal review cadence"
        if event_proximity_state == EventProximityState.FAR and position_tier == SuggestedTier.HALF:
            return "Holding allowed if thesis and price action remain aligned"
        if event_proximity_state == EventProximityState.NEAR and position_tier == SuggestedTier.STARTER:
            return "Holding allowed only with elevated review caution"
        if event_proximity_state == EventProximityState.NEAR and position_tier == SuggestedTier.HALF:
            return "Do not initiate or keep half-tier through event window; downgrade required"
        raise ValueError("M6 does not allow ticketing in too_close event windows.")

    def _pre_event_reduce_rule(
        self,
        event_proximity_state: EventProximityState,
        position_tier: SuggestedTier,
    ) -> str:
        if event_proximity_state == EventProximityState.FAR:
            return "No forced pre-event reduction"
        if event_proximity_state == EventProximityState.NEAR and position_tier == SuggestedTier.STARTER:
            return "Review for partial reduction before event"
        if event_proximity_state == EventProximityState.NEAR and position_tier == SuggestedTier.HALF:
            return "Reduce to starter before event"
        raise ValueError("M6 does not allow ticketing in too_close event windows.")

    def _post_event_add_rule(self, position_tier: SuggestedTier) -> str:
        if position_tier == SuggestedTier.STARTER:
            return "May consider adding only after re-running gatekeeping"
        if position_tier == SuggestedTier.HALF:
            return "No automatic add; require new ticket cycle"
        return "No add allowed"

    def _trade_ticket_final(
        self,
        *,
        execution_symbol: str,
        position_tier: SuggestedTier,
        entry_zone_final: dict[str, float],
        hard_stop_final: float,
        soft_target_final: float,
        price_invalidation: str,
        thesis_invalidation: str,
        event_invalidation: str,
        time_stop: str,
        event_hold_rule: str,
        pre_event_reduce_rule: str,
        post_event_add_rule: str,
    ) -> str:
        return "\n".join(
            [
                "Section 1 - Instrument",
                f"execution_symbol: {execution_symbol}",
                f"position_tier: {position_tier.value}",
                "Section 2 - Entry",
                f"entry_zone_final: {entry_zone_final['low']:.6f} to {entry_zone_final['high']:.6f}",
                "Section 3 - Risk",
                f"hard_stop_final: {hard_stop_final:.6f}",
                f"price_invalidation: {price_invalidation}",
                f"thesis_invalidation: {thesis_invalidation}",
                f"event_invalidation: {event_invalidation}",
                f"time_stop: {time_stop}",
                "Section 4 - Reward",
                f"soft_target_final: {soft_target_final:.6f}",
                "Section 5 - Event Handling",
                f"event_hold_rule: {event_hold_rule}",
                f"pre_event_reduce_rule: {pre_event_reduce_rule}",
                f"post_event_add_rule: {post_event_add_rule}",
            ]
        )
