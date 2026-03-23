from __future__ import annotations

import math

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    DivergenceState,
    EpisodeSnapshot,
    ExpiryProximityState,
    GateColor,
    GateDecisionContract,
    GatekeepingDecision,
    RatesRelativeFairValueOutput,
    RegimeDecision,
    RegimeState,
    ResearchRiskTemplate,
    SignalSupport,
    SuggestedTier,
    WatchlistItem,
    WatchlistStatus,
)

_BLOCKER_PRIORITY = (
    "regime_invalid",
    "setup_blocked",
    "regime_valuation_conflict",
    "risk_template_blocked",
    "risk_template_incomplete",
    "research_zone_blocked",
    "research_zone_missing",
    "research_ticket_invalid",
    "missing_days_to_expiry",
    "missing_exec_last",
    "malformed_exec_last",
    "execution_reference_not_canonical",
    "execution_stale",
    "contract_too_close",
    "spread_too_wide",
    "malformed_execution_spread",
    "malformed_execution_reference_zone",
    "large_deviation",
)

_DOWNGRADE_PRIORITY = (
    "setup_watchlist_only",
    "setup_qualified_only",
    "risk_template_partial",
    "medium_deviation",
    "expiry_near",
    "basis_deviation_flag",
    "regime_neutral",
    "valuation_fallback",
)


def _is_finite_number(value: float | None) -> bool:
    return value is not None and math.isfinite(value)


def _ordered_reasons(reasons: list[str], priority_order: tuple[str, ...]) -> tuple[str, ...]:
    priority = {name: idx for idx, name in enumerate(priority_order)}
    return tuple(sorted(dict.fromkeys(reasons), key=lambda item: priority.get(item, len(priority_order))))


def _format_metric(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "unavailable"
    return f"{value:.5f}"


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
        valuation_output: RatesRelativeFairValueOutput,
    ) -> GatekeepingDecision:
        execution = context.execution_snapshot

        trend_support_state = self._trend_support_state(context)
        deviation_state, live_vs_research_deviation, deviation_measure_status, anomaly_flags = self._deviation_state(
            execution.last,
            research_risk_template.execution_reference_zone,
            research_risk_template.research_entry_zone,
        )
        expiry_proximity_state = self._expiry_proximity_state(execution.days_to_expiry)
        execution_spread = execution.spread

        ta_signal = trend_support_state
        price_action_signal = self._price_action_signal(trend_support_state, deviation_state)

        base_gate, base_tier = self._gate_from_table(
            trend_support_state=trend_support_state,
            deviation_state=deviation_state,
            expiry_proximity_state=expiry_proximity_state,
        )

        if not _is_finite_number(execution_spread):
            anomaly_flags = (*anomaly_flags, "execution_spread_non_finite")

        hard_blockers = self._hard_blockers(
            context=context,
            regime_decision=regime_decision,
            watchlist_item=watchlist_item,
            research_risk_template=research_risk_template,
            expiry_proximity_state=expiry_proximity_state,
            deviation_state=deviation_state,
            deviation_measure_status=deviation_measure_status,
            execution_spread=execution_spread,
            anomaly_flags=anomaly_flags,
        )
        downgrade_reasons = self._downgrade_reasons(
            context=context,
            regime_decision=regime_decision,
            watchlist_item=watchlist_item,
            research_risk_template=research_risk_template,
            valuation_output=valuation_output,
            deviation_state=deviation_state,
            deviation_measure_status=deviation_measure_status,
            expiry_proximity_state=expiry_proximity_state,
        )
        informational_annotations = self._informational_annotations(
            trend_support_state=trend_support_state,
            price_action_signal=price_action_signal,
            expiry_proximity_state=expiry_proximity_state,
            deviation_measure_status=deviation_measure_status,
            research_risk_template=research_risk_template,
            valuation_output=valuation_output,
        )
        overall_gate, suggested_tier, precedence_trace = self._apply_precedence(
            base_gate=base_gate,
            base_tier=base_tier,
            hard_blockers=hard_blockers,
            downgrade_reasons=downgrade_reasons,
        )
        approval_recommendation = self._approval_recommendation(overall_gate, suggested_tier)
        gate_confidence = self._gate_confidence(
            valuation_output=valuation_output,
            watchlist_item=watchlist_item,
            research_risk_template=research_risk_template,
            overall_gate=overall_gate,
        )
        gate_summary = self._gate_summary(
            overall_gate=overall_gate,
            suggested_tier=suggested_tier,
            hard_blockers=hard_blockers,
            downgrade_reasons=downgrade_reasons,
            watchlist_item=watchlist_item,
            research_risk_template=research_risk_template,
        )

        gate_conflict_flag = not (
            trend_support_state == SignalSupport.SUPPORT
            and deviation_state == DivergenceState.SMALL
            and expiry_proximity_state == ExpiryProximityState.SAFE
            and not context.basis_deviation_flag
            and regime_decision.regime_state == RegimeState.SHORT_EUR_FAVORABLE
        )
        final_gate_note_auto = (
            f"Regime={regime_decision.regime_state.value}; "
            f"Episode={episode_snapshot.episode_state.value}; "
            f"Trend={trend_support_state.value}; Deviation={deviation_state.value}; "
            f"Expiry={expiry_proximity_state.value}; "
            f"Gate={overall_gate.value}; Tier={suggested_tier.value}."
        )

        reasons = [
            f"live_vs_research_deviation={_format_metric(live_vs_research_deviation)}",
            f"execution_spread={_format_metric(execution_spread)}",
            f"episode_state={episode_snapshot.episode_state.value}",
            f"regime_state={regime_decision.regime_state.value}",
            f"valuation_state={valuation_output.mispricing_state}",
            f"valuation_zscore={_format_metric(valuation_output.mispricing_zscore)}",
            f"valuation_fallback={str(valuation_output.fallback_applied).lower()}",
            f"setup_state={watchlist_item.setup_contract.setup_state if watchlist_item.setup_contract is not None else 'missing'}",
            (
                "template_quality_state="
                + (
                    research_risk_template.risk_template_contract.template_quality_state
                    if research_risk_template.risk_template_contract is not None
                    else "missing"
                )
            ),
        ]
        if informational_annotations:
            reasons.append("informational_annotations=" + ",".join(informational_annotations))
        if downgrade_reasons:
            reasons.append("downgrade_reasons=" + ",".join(downgrade_reasons))
        if hard_blockers:
            reasons.append("blocker_reasons=" + ",".join(hard_blockers))
        if anomaly_flags:
            reasons.append("anomaly_flags=" + ",".join(anomaly_flags))
        if precedence_trace:
            reasons.append("precedence_trace=" + ",".join(precedence_trace))

        gate_downgrade_rule_result = (
            "none" if not downgrade_reasons and not hard_blockers else ",".join(downgrade_reasons + hard_blockers)
        )
        decision_contract = GateDecisionContract(
            contract_version="m5.v1",
            decision_owner="m5_final_gatekeeping",
            blocker_reasons=hard_blockers,
            downgrade_reasons=downgrade_reasons,
            informational_annotations=informational_annotations,
            anomaly_flags=tuple(anomaly_flags),
            precedence_trace=precedence_trace,
            deviation_measure_status=deviation_measure_status,
            base_gate=base_gate,
            base_tier=base_tier,
            final_gate=overall_gate,
            final_tier=suggested_tier,
            approval_recommendation=approval_recommendation,
            gate_confidence=gate_confidence,
            gate_summary=gate_summary,
            legacy_fields_retained=(
                "gate_downgrade_rule_result",
                "reasons",
            ),
        )
        return GatekeepingDecision(
            ta_signal=ta_signal,
            price_action_signal=price_action_signal,
            live_vs_research_deviation=live_vs_research_deviation,
            gate_downgrade_rule_result=gate_downgrade_rule_result,
            overall_gate=overall_gate,
            suggested_tier=suggested_tier,
            gate_conflict_flag=gate_conflict_flag,
            final_gate_note_auto=final_gate_note_auto,
            trend_support_state=trend_support_state,
            deviation_state=deviation_state,
            expiry_proximity_state=expiry_proximity_state,
            decision_contract=decision_contract,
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
        execution_reference_zone,
        research_entry_zone: dict[str, float] | None,
    ) -> tuple[DivergenceState, float | None, str, tuple[str, ...]]:
        zone_bounds = (
            execution_reference_zone.zone_bounds
            if execution_reference_zone is not None and execution_reference_zone.zone_bounds is not None
            else research_entry_zone
        )
        if zone_bounds is None:
            status = "unavailable"
            if execution_reference_zone is not None:
                status = execution_reference_zone.availability_status
            return DivergenceState.LARGE, None, status, ()

        if not _is_finite_number(execution_last):
            return DivergenceState.LARGE, None, "malformed", ("execution_last_non_finite",)

        low = zone_bounds["low"]
        high = zone_bounds["high"]
        if not _is_finite_number(low) or not _is_finite_number(high):
            return DivergenceState.LARGE, None, "malformed", ("execution_reference_zone_non_finite",)
        if low <= execution_last <= high:
            deviation = 0.0
        else:
            deviation = min(abs(execution_last - low), abs(execution_last - high))

        if deviation <= self.config.deviation_medium_threshold:
            return DivergenceState.SMALL, deviation, "measured", ()
        if deviation <= self.config.deviation_large_threshold:
            return DivergenceState.MEDIUM, deviation, "measured", ()
        return DivergenceState.LARGE, deviation, "measured", ()

    def _hard_blockers(
        self,
        *,
        context: CanonicalMarketContext,
        regime_decision: RegimeDecision,
        watchlist_item: WatchlistItem,
        research_risk_template: ResearchRiskTemplate,
        expiry_proximity_state: ExpiryProximityState,
        deviation_state: DivergenceState,
        deviation_measure_status: str,
        execution_spread: float,
        anomaly_flags: tuple[str, ...],
    ) -> tuple[str, ...]:
        execution = context.execution_snapshot
        blockers: list[str] = []
        if self.config.enable_regime_layer and regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID:
            blockers.append("regime_invalid")
        setup_contract = watchlist_item.setup_contract
        if setup_contract is not None:
            if setup_contract.setup_state == "blocked":
                blockers.append("setup_blocked")
            if setup_contract.alignment_blocker == "valuation_regime_conflict":
                blockers.append("regime_valuation_conflict")
        if watchlist_item.watchlist_status == WatchlistStatus.OFF:
            blockers.append("watchlist_off")

        zone_contract = research_risk_template.execution_reference_zone
        risk_template_contract = research_risk_template.risk_template_contract
        if risk_template_contract is not None:
            if risk_template_contract.template_quality_state == "blocked":
                blockers.append("risk_template_blocked")
            elif risk_template_contract.template_quality_state == "missing_dependency":
                blockers.append("risk_template_incomplete")
        if zone_contract is not None and zone_contract.availability_status == "blocked":
            blockers.append("research_zone_blocked")
        elif zone_contract is not None and zone_contract.availability_status in {"missing", "unavailable"}:
            blockers.append("research_zone_missing")
        elif not research_risk_template.is_valid:
            blockers.append("research_ticket_invalid")

        if execution.days_to_expiry is None:
            blockers.append("missing_days_to_expiry")
        if execution.last is None:
            blockers.append("missing_exec_last")
        if "execution_last_non_finite" in anomaly_flags:
            blockers.append("malformed_exec_last")
        quote_reference_allowed = True
        if context.m0_contract is not None:
            quote_reference_allowed = bool(
                context.m0_contract.provenance.get(
                    "quote_fallback_canonical_execution_allowed",
                    True,
                )
            )
        if not quote_reference_allowed:
            blockers.append("execution_reference_not_canonical")
        if context.execution_stale:
            blockers.append("execution_stale")
        if expiry_proximity_state == ExpiryProximityState.TOO_CLOSE:
            blockers.append("contract_too_close")
        if _is_finite_number(execution_spread):
            if execution_spread > self.config.max_execution_spread:
                blockers.append("spread_too_wide")
        else:
            blockers.append("malformed_execution_spread")
        if "execution_reference_zone_non_finite" in anomaly_flags:
            blockers.append("malformed_execution_reference_zone")
        if deviation_state == DivergenceState.LARGE and deviation_measure_status == "measured":
            blockers.append("large_deviation")

        return _ordered_reasons(blockers, _BLOCKER_PRIORITY)

    def _downgrade_reasons(
        self,
        *,
        context: CanonicalMarketContext,
        regime_decision: RegimeDecision,
        watchlist_item: WatchlistItem,
        research_risk_template: ResearchRiskTemplate,
        valuation_output: RatesRelativeFairValueOutput,
        deviation_state: DivergenceState,
        deviation_measure_status: str,
        expiry_proximity_state: ExpiryProximityState,
    ) -> tuple[str, ...]:
        reasons: list[str] = []
        if deviation_state == DivergenceState.MEDIUM and deviation_measure_status == "measured":
            reasons.append("medium_deviation")
        if expiry_proximity_state == ExpiryProximityState.NEAR:
            reasons.append("expiry_near")
        if context.basis_deviation_flag:
            reasons.append("basis_deviation_flag")
        if self.config.enable_regime_layer and regime_decision.regime_state == RegimeState.NEUTRAL:
            reasons.append("regime_neutral")
        setup_contract = watchlist_item.setup_contract
        if setup_contract is not None:
            if setup_contract.setup_state == "watchlist":
                reasons.append("setup_watchlist_only")
            elif setup_contract.setup_state == "qualified":
                reasons.append("setup_qualified_only")
            reasons.extend(setup_contract.qualification_downgrades)
        risk_template_contract = research_risk_template.risk_template_contract
        if risk_template_contract is not None and risk_template_contract.template_quality_state == "partial":
            reasons.append("risk_template_partial")
        if valuation_output.fallback_applied:
            reasons.append("valuation_fallback")
        return _ordered_reasons(reasons, _DOWNGRADE_PRIORITY)

    def _informational_annotations(
        self,
        *,
        trend_support_state: SignalSupport,
        price_action_signal: SignalSupport,
        expiry_proximity_state: ExpiryProximityState,
        deviation_measure_status: str,
        research_risk_template: ResearchRiskTemplate,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> tuple[str, ...]:
        zone_status = (
            "unknown"
            if research_risk_template.execution_reference_zone is None
            else research_risk_template.execution_reference_zone.availability_status
        )
        annotations = [
            f"trend_support={trend_support_state.value}",
            f"price_action_signal={price_action_signal.value}",
            f"expiry_proximity={expiry_proximity_state.value}",
            f"deviation_measure_status={deviation_measure_status}",
            f"execution_reference_zone_status={zone_status}",
            f"valuation_state={valuation_output.mispricing_state}",
            f"valuation_model_version={valuation_output.model_version}",
        ]
        if valuation_output.fallback_applied:
            annotations.append("valuation_fallback_applied")
        if valuation_output.mispricing_zscore is not None:
            if abs(valuation_output.mispricing_zscore) >= self.config.rrfv_large_zscore_threshold:
                annotations.append("valuation_significance_high")
            elif abs(valuation_output.mispricing_zscore) >= self.config.rrfv_medium_zscore_threshold:
                annotations.append("valuation_significance_medium")
        return tuple(annotations)

    def _apply_precedence(
        self,
        *,
        base_gate: GateColor,
        base_tier: SuggestedTier,
        hard_blockers: tuple[str, ...],
        downgrade_reasons: tuple[str, ...],
    ) -> tuple[GateColor, SuggestedTier, tuple[str, ...]]:
        final_gate = base_gate
        final_tier = base_tier
        precedence_trace = [f"base_table={base_gate.value}/{base_tier.value}"]

        if hard_blockers:
            precedence_trace.append("hard_blockers_override=red/none")
            return GateColor.RED, SuggestedTier.NONE, tuple(precedence_trace)

        green_cap_reasons = [
            reason
            for reason in downgrade_reasons
            if reason == "basis_deviation_flag"
            or (reason == "regime_neutral" and self.config.regime_neutral_gate_cap)
        ]
        if final_gate == GateColor.GREEN and green_cap_reasons:
            final_gate = GateColor.AMBER
            final_tier = SuggestedTier.STARTER
            precedence_trace.append("green_cap_to_amber=" + ",".join(green_cap_reasons))
        else:
            precedence_trace.append("table_outcome_retained")

        return final_gate, final_tier, tuple(precedence_trace)

    @staticmethod
    def _approval_recommendation(overall_gate: GateColor, suggested_tier: SuggestedTier) -> str:
        if overall_gate == GateColor.RED:
            return "manual_reject"
        if overall_gate == GateColor.AMBER:
            return f"manual_review_{suggested_tier.value}"
        return "manual_gate_ready"

    @staticmethod
    def _clamp_confidence(value: float) -> float:
        return max(0.0, min(1.0, value))

    def _gate_confidence(
        self,
        *,
        valuation_output: RatesRelativeFairValueOutput,
        watchlist_item: WatchlistItem,
        research_risk_template: ResearchRiskTemplate,
        overall_gate: GateColor,
    ) -> float:
        confidence = 0.50 if valuation_output.model_confidence is None else valuation_output.model_confidence
        setup_contract = watchlist_item.setup_contract
        if setup_contract is not None:
            if setup_contract.setup_state == "draftable":
                confidence += 0.10
            elif setup_contract.setup_state == "qualified":
                confidence += 0.03
            elif setup_contract.setup_state == "watchlist":
                confidence -= 0.08
            elif setup_contract.setup_state == "blocked":
                confidence -= 0.18
        risk_template_contract = research_risk_template.risk_template_contract
        if risk_template_contract is not None:
            if risk_template_contract.template_quality_state == "complete":
                confidence += 0.08
            elif risk_template_contract.template_quality_state == "partial":
                confidence -= 0.05
            else:
                confidence -= 0.15
        if valuation_output.fallback_applied:
            confidence -= 0.10
        if overall_gate == GateColor.RED:
            confidence -= 0.10
        return self._clamp_confidence(confidence)

    def _gate_summary(
        self,
        *,
        overall_gate: GateColor,
        suggested_tier: SuggestedTier,
        hard_blockers: tuple[str, ...],
        downgrade_reasons: tuple[str, ...],
        watchlist_item: WatchlistItem,
        research_risk_template: ResearchRiskTemplate,
    ) -> str:
        setup_state = "missing" if watchlist_item.setup_contract is None else watchlist_item.setup_contract.setup_state
        template_quality = (
            "missing"
            if research_risk_template.risk_template_contract is None
            else research_risk_template.risk_template_contract.template_quality_state
        )
        if hard_blockers:
            return (
                f"Gate={overall_gate.value}; setup_state={setup_state}; template_quality={template_quality}; "
                f"blocked_by={','.join(hard_blockers)}."
            )
        if downgrade_reasons:
            return (
                f"Gate={overall_gate.value}; tier={suggested_tier.value}; setup_state={setup_state}; "
                f"template_quality={template_quality}; downgrades={','.join(downgrade_reasons)}."
            )
        return (
            f"Gate={overall_gate.value}; tier={suggested_tier.value}; "
            f"setup_state={setup_state}; template_quality={template_quality}; ready_for_manual_review."
        )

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
        expiry_proximity_state: ExpiryProximityState,
    ) -> tuple[GateColor, SuggestedTier]:
        if trend_support_state == SignalSupport.CONFLICT:
            return GateColor.RED, SuggestedTier.NONE
        if expiry_proximity_state == ExpiryProximityState.TOO_CLOSE:
            return GateColor.RED, SuggestedTier.NONE
        if deviation_state == DivergenceState.LARGE:
            return GateColor.RED, SuggestedTier.NONE

        if trend_support_state == SignalSupport.SUPPORT and deviation_state == DivergenceState.SMALL:
            if expiry_proximity_state == ExpiryProximityState.SAFE:
                return GateColor.GREEN, SuggestedTier.HALF
            return GateColor.AMBER, SuggestedTier.STARTER

        if trend_support_state == SignalSupport.SUPPORT and deviation_state == DivergenceState.MEDIUM:
            if expiry_proximity_state == ExpiryProximityState.TOO_CLOSE:
                return GateColor.RED, SuggestedTier.NONE
            return GateColor.AMBER, SuggestedTier.STARTER

        if trend_support_state == SignalSupport.NEUTRAL and deviation_state == DivergenceState.SMALL:
            if expiry_proximity_state == ExpiryProximityState.SAFE:
                return GateColor.AMBER, SuggestedTier.STARTER
            return GateColor.RED, SuggestedTier.NONE

        return GateColor.RED, SuggestedTier.NONE
