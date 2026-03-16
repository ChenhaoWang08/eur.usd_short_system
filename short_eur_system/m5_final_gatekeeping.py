from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    DivergenceState,
    EpisodeSnapshot,
    EventProximityState,
    ExpiryProximityState,
    GateColor,
    GatekeepingDecision,
    RegimeDecision,
    RegimeState,
    ResearchRiskTemplate,
    SignalSupport,
    SuggestedTier,
    WatchlistItem,
    WatchlistStatus,
)


class FinalGatekeepingEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        watchlist_item: WatchlistItem,
        research_risk_template: ResearchRiskTemplate,
    ) -> GatekeepingDecision:
        execution = context.execution_snapshot

        trend_support_state = self._trend_support_state(context)
        deviation_state, live_vs_research_deviation = self._deviation_state(
            execution.last,
            research_risk_template.research_entry_zone,
        )
        event_proximity_state = self._event_proximity_state(context)
        expiry_proximity_state = self._expiry_proximity_state(execution.days_to_expiry)

        ta_signal = trend_support_state
        price_action_signal = self._price_action_signal(trend_support_state, deviation_state)

        overall_gate, suggested_tier = self._gate_from_table(
            trend_support_state=trend_support_state,
            deviation_state=deviation_state,
            event_proximity_state=event_proximity_state,
            expiry_proximity_state=expiry_proximity_state,
        )

        hard_blockers: list[str] = []
        if self.config.enable_regime_layer and regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID:
            hard_blockers.append("regime_invalid")
        if watchlist_item.watchlist_status == WatchlistStatus.OFF:
            hard_blockers.append("watchlist_off")
        if not research_risk_template.is_valid:
            hard_blockers.append("research_ticket_invalid")
        if execution.days_to_expiry is None:
            hard_blockers.append("missing_days_to_expiry")
        if execution.last is None:
            hard_blockers.append("missing_exec_last")
        if context.execution_stale:
            hard_blockers.append("execution_stale")
        if event_proximity_state == EventProximityState.TOO_CLOSE:
            hard_blockers.append("event_too_close")
        if expiry_proximity_state == ExpiryProximityState.TOO_CLOSE:
            hard_blockers.append("contract_too_close")
        if execution.spread > self.config.max_execution_spread:
            hard_blockers.append("spread_too_wide")

        if hard_blockers:
            overall_gate = GateColor.RED
            suggested_tier = SuggestedTier.NONE

        downgrade_reasons: list[str] = []
        if deviation_state == DivergenceState.MEDIUM:
            downgrade_reasons.append("medium_deviation")
        if deviation_state == DivergenceState.LARGE:
            downgrade_reasons.append("large_deviation")
        if event_proximity_state == EventProximityState.NEAR:
            downgrade_reasons.append("event_near")
        if expiry_proximity_state == ExpiryProximityState.NEAR:
            downgrade_reasons.append("expiry_near")
        if context.basis_deviation_flag:
            downgrade_reasons.append("basis_deviation_flag")
            if overall_gate == GateColor.GREEN:
                overall_gate = GateColor.AMBER
                suggested_tier = SuggestedTier.STARTER
        if self.config.enable_regime_layer and regime_decision.regime_state == RegimeState.NEUTRAL:
            downgrade_reasons.append("regime_neutral")
            if self.config.regime_neutral_gate_cap and overall_gate == GateColor.GREEN:
                overall_gate = GateColor.AMBER
                suggested_tier = SuggestedTier.STARTER
        if deviation_state == DivergenceState.LARGE:
            overall_gate = GateColor.RED
            suggested_tier = SuggestedTier.NONE

        gate_conflict_flag = not (
            trend_support_state == SignalSupport.SUPPORT
            and deviation_state == DivergenceState.SMALL
            and event_proximity_state == EventProximityState.FAR
            and expiry_proximity_state == ExpiryProximityState.SAFE
            and not context.basis_deviation_flag
            and regime_decision.regime_state == RegimeState.SHORT_EUR_FAVORABLE
        )
        final_gate_note_auto = (
            f"Regime={regime_decision.regime_state.value}; "
            f"Episode={episode_snapshot.episode_state.value}; "
            f"Trend={trend_support_state.value}; Deviation={deviation_state.value}; "
            f"Event={event_proximity_state.value}; Expiry={expiry_proximity_state.value}; "
            f"Gate={overall_gate.value}; Tier={suggested_tier.value}."
        )

        reasons = [
            f"live_vs_research_deviation={live_vs_research_deviation:.5f}",
            f"execution_spread={execution.spread:.5f}",
            f"episode_state={episode_snapshot.episode_state.value}",
            f"regime_state={regime_decision.regime_state.value}",
        ]
        if downgrade_reasons:
            reasons.append("downgrade_reasons=" + ",".join(downgrade_reasons))
        if hard_blockers:
            reasons.append("hard_blockers=" + ",".join(hard_blockers))

        gate_downgrade_rule_result = (
            "none" if not downgrade_reasons and not hard_blockers else ",".join(downgrade_reasons + hard_blockers)
        )
        return GatekeepingDecision(
            ta_signal=ta_signal,
            price_action_signal=price_action_signal,
            live_vs_research_deviation=live_vs_research_deviation,
            gate_downgrade_rule_result=gate_downgrade_rule_result,
            event_proximity_rule_result=event_proximity_state,
            overall_gate=overall_gate,
            suggested_tier=suggested_tier,
            gate_conflict_flag=gate_conflict_flag,
            final_gate_note_auto=final_gate_note_auto,
            trend_support_state=trend_support_state,
            deviation_state=deviation_state,
            event_proximity_state=event_proximity_state,
            expiry_proximity_state=expiry_proximity_state,
            reasons=tuple(reasons),
        )

    def _trend_support_state(self, context: CanonicalMarketContext) -> SignalSupport:
        execution = context.execution_snapshot
        below_vwap = execution.last <= execution.session_vwap
        bar_supportive = execution.bar_close <= execution.bar_open and execution.last <= execution.bar_close
        reversed_higher = execution.last > execution.session_vwap and execution.bar_close > execution.bar_open
        if below_vwap and bar_supportive:
            return SignalSupport.SUPPORT
        if reversed_higher:
            return SignalSupport.CONFLICT
        return SignalSupport.NEUTRAL

    def _deviation_state(
        self,
        execution_last: float,
        research_entry_zone: dict[str, float] | None,
    ) -> tuple[DivergenceState, float]:
        if research_entry_zone is None:
            return DivergenceState.LARGE, float("inf")

        low = research_entry_zone["low"]
        high = research_entry_zone["high"]
        if low <= execution_last <= high:
            deviation = 0.0
        else:
            deviation = min(abs(execution_last - low), abs(execution_last - high))

        if deviation <= self.config.deviation_medium_threshold:
            return DivergenceState.SMALL, deviation
        if deviation <= self.config.deviation_large_threshold:
            return DivergenceState.MEDIUM, deviation
        return DivergenceState.LARGE, deviation

    def _event_proximity_state(self, context: CanonicalMarketContext) -> EventProximityState:
        hours_to_event = abs(context.research_snapshot.hours_to_event)
        if hours_to_event <= self.config.event_too_close_hours:
            return EventProximityState.TOO_CLOSE
        if hours_to_event <= self.config.event_near_hours:
            return EventProximityState.NEAR
        return EventProximityState.FAR

    def _expiry_proximity_state(self, days_to_expiry: int) -> ExpiryProximityState:
        if days_to_expiry <= self.config.expiry_too_close_days:
            return ExpiryProximityState.TOO_CLOSE
        if days_to_expiry <= self.config.expiry_near_days:
            return ExpiryProximityState.NEAR
        return ExpiryProximityState.SAFE

    def _price_action_signal(
        self,
        trend_support_state: SignalSupport,
        deviation_state: DivergenceState,
    ) -> SignalSupport:
        if trend_support_state == SignalSupport.CONFLICT:
            return SignalSupport.CONFLICT
        if trend_support_state == SignalSupport.SUPPORT and deviation_state == DivergenceState.SMALL:
            return SignalSupport.SUPPORT
        if trend_support_state == SignalSupport.SUPPORT and deviation_state == DivergenceState.MEDIUM:
            return SignalSupport.NEUTRAL
        if trend_support_state == SignalSupport.SUPPORT and deviation_state == DivergenceState.LARGE:
            return SignalSupport.CONFLICT
        if trend_support_state == SignalSupport.NEUTRAL and deviation_state == DivergenceState.LARGE:
            return SignalSupport.CONFLICT
        return SignalSupport.NEUTRAL

    def _gate_from_table(
        self,
        *,
        trend_support_state: SignalSupport,
        deviation_state: DivergenceState,
        event_proximity_state: EventProximityState,
        expiry_proximity_state: ExpiryProximityState,
    ) -> tuple[GateColor, SuggestedTier]:
        if trend_support_state == SignalSupport.CONFLICT:
            return GateColor.RED, SuggestedTier.NONE
        if event_proximity_state == EventProximityState.TOO_CLOSE:
            return GateColor.RED, SuggestedTier.NONE
        if expiry_proximity_state == ExpiryProximityState.TOO_CLOSE:
            return GateColor.RED, SuggestedTier.NONE
        if deviation_state == DivergenceState.LARGE:
            return GateColor.RED, SuggestedTier.NONE

        if trend_support_state == SignalSupport.SUPPORT and deviation_state == DivergenceState.SMALL:
            if event_proximity_state == EventProximityState.FAR and expiry_proximity_state == ExpiryProximityState.SAFE:
                return GateColor.GREEN, SuggestedTier.HALF
            return GateColor.AMBER, SuggestedTier.STARTER

        if trend_support_state == SignalSupport.SUPPORT and deviation_state == DivergenceState.MEDIUM:
            if event_proximity_state == EventProximityState.TOO_CLOSE or expiry_proximity_state == ExpiryProximityState.TOO_CLOSE:
                return GateColor.RED, SuggestedTier.NONE
            return GateColor.AMBER, SuggestedTier.STARTER

        if trend_support_state == SignalSupport.NEUTRAL and deviation_state == DivergenceState.SMALL:
            if event_proximity_state in {EventProximityState.FAR, EventProximityState.NEAR}:
                if expiry_proximity_state == ExpiryProximityState.SAFE:
                    return GateColor.AMBER, SuggestedTier.STARTER
            return GateColor.RED, SuggestedTier.NONE

        return GateColor.RED, SuggestedTier.NONE
