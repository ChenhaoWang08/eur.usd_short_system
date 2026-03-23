from __future__ import annotations

from datetime import timedelta

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    EventDriverPack,
    RatesRelativeFairValueOutput,
    RegimeDecision,
    RegimeDecisionContract,
    RegimeState,
)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class RegimeLayerEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> RegimeDecision:
        research = context.research_snapshot
        as_of = research.as_of
        fair_value_estimate, valuation_input_mode = self._canonical_valuation_reference(
            context=context,
            valuation_output=valuation_output,
        )
        price_gap = research.eurusd_spot - fair_value_estimate

        policy_score = event_driver_pack.front_end_policy_driver or 0.0
        curve_score = event_driver_pack.curve_confirmation_driver or 0.0
        long_end_score = event_driver_pack.long_end_relative_growth_driver or 0.0
        macro_score = max(
            long_end_score,
            curve_score,
        )
        fx_location_score = self._fx_location_score(price_gap)
        regime_confidence = _clamp(
            (0.35 * policy_score)
            + (0.25 * curve_score)
            + (0.25 * macro_score)
            + (0.15 * fx_location_score)
        )

        regime_state = self._regime_state(
            policy_score=policy_score,
            curve_score=curve_score,
            macro_score=macro_score,
            price_gap=price_gap,
            regime_confidence=regime_confidence,
        )
        if not self.config.enable_regime_layer:
            regime_state = RegimeState.SHORT_EUR_FAVORABLE
        regime_version_id = f"{as_of:%Y%m%dT%H%M%SZ}-{regime_state.value}"
        regime_half_life_hint = as_of + timedelta(days=self.config.regime_half_life_days)
        break_conditions = self._break_conditions()
        refresh_reason = self._refresh_reason(
            regime_state=regime_state,
            policy_score=policy_score,
            curve_score=curve_score,
            macro_score=macro_score,
            price_gap=price_gap,
        )
        summary = (
            f"Regime={regime_state.value}; confidence={regime_confidence:.2f}; "
            f"policy={policy_score:.2f}; curve={curve_score:.2f}; "
            f"macro={macro_score:.2f}; fx_location={fx_location_score:.2f}."
        )
        change_log = (
            {
                "recorded_at": as_of,
                "previous_regime_state": None,
                "new_regime_state": regime_state.value,
                "reason": refresh_reason,
            },
        )
        decision_contract = self._decision_contract(
            context=context,
            event_driver_pack=event_driver_pack,
            valuation_output=valuation_output,
            regime_state=regime_state,
            regime_confidence=regime_confidence,
            price_gap=price_gap,
            fair_value_estimate=fair_value_estimate,
            valuation_input_mode=valuation_input_mode,
            policy_score=policy_score,
            curve_score=curve_score,
            long_end_score=long_end_score,
            macro_score=macro_score,
            fx_location_score=fx_location_score,
        )

        return RegimeDecision(
            regime_state=regime_state,
            regime_confidence=regime_confidence,
            regime_version_id=regime_version_id,
            regime_start_time=as_of,
            regime_half_life_hint=regime_half_life_hint,
            regime_break_conditions=break_conditions,
            regime_refresh_reason=refresh_reason,
            regime_summary_auto=summary,
            regime_change_log=change_log,
            decision_contract=decision_contract,
        )

    def _decision_contract(
        self,
        *,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        valuation_output: RatesRelativeFairValueOutput,
        regime_state: RegimeState,
        regime_confidence: float,
        price_gap: float,
        fair_value_estimate: float,
        valuation_input_mode: str,
        policy_score: float,
        curve_score: float,
        long_end_score: float,
        macro_score: float,
        fx_location_score: float,
    ) -> RegimeDecisionContract:
        m1_evidence = event_driver_pack.evidence_contract
        ambiguity_flags = self._ambiguity_flags(
            regime_state=regime_state,
            regime_confidence=regime_confidence,
        )
        insufficiency_flags = self._insufficiency_flags(
            event_driver_pack=event_driver_pack,
            valuation_output=valuation_output,
        )
        conflict_flags = self._conflict_flags(
            policy_score=policy_score,
            curve_score=curve_score,
            long_end_score=long_end_score,
            fx_location_score=fx_location_score,
        )
        return RegimeDecisionContract(
            contract_version="m1_5.v1",
            decision_owner="m1_5_regime_layer",
            downstream_boundary="episode_ticketability_not_owned",
            decision_state=regime_state,
            evidence_inputs={
                "eurusd_spot": context.research_snapshot.eurusd_spot,
                "fair_value_estimate": fair_value_estimate,
                "price_gap": price_gap,
                "front_end_policy_impulse_bp": context.research_snapshot.front_end_policy_impulse_bp,
                "m1_driver_strength_score": event_driver_pack.driver_strength_score,
            },
            evidence_trace={
                "policy_score": policy_score,
                "curve_score": curve_score,
                "long_end_score": long_end_score,
                "macro_score": macro_score,
                "fx_location_score": fx_location_score,
                "valuation_input_mode": valuation_input_mode,
                "valuation_availability_status": valuation_output.availability_status,
                "valuation_fallback_applied": valuation_output.fallback_applied,
                "valuation_source_reference": valuation_output.source_reference,
                "m1_support_signals": () if m1_evidence is None else m1_evidence.support_signals,
                "m1_weakness_signals": () if m1_evidence is None else m1_evidence.weakness_signals,
                "m1_uncertainty_flags": () if m1_evidence is None else m1_evidence.uncertainty_flags,
            },
            confidence_trace={
                "policy_weight": 0.35,
                "curve_weight": 0.25,
                "macro_weight": 0.25,
                "fx_location_weight": 0.15,
                "weighted_policy": 0.35 * policy_score,
                "weighted_curve": 0.25 * curve_score,
                "weighted_macro": 0.25 * macro_score,
                "weighted_fx_location": 0.15 * fx_location_score,
                "regime_confidence": regime_confidence,
                "favorable_threshold": self.config.regime_favorable_threshold,
                "invalid_threshold": self.config.regime_invalid_threshold,
            },
            ambiguity_flags=ambiguity_flags,
            insufficiency_flags=insufficiency_flags,
            conflict_flags=conflict_flags,
            provenance={
                "research_source_tag": context.research_snapshot.source_tag,
                "research_data_mode": context.research_snapshot.data_mode,
                "research_as_of": context.research_snapshot.as_of,
                "m0_contract_version": None if context.m0_contract is None else context.m0_contract.contract_version,
                "m1_contract_version": None if m1_evidence is None else m1_evidence.contract_version,
                "execution_not_used": True,
                "regime_layer_enabled": self.config.enable_regime_layer,
                "valuation_contract_version": valuation_output.contract_version,
                "valuation_model_version": valuation_output.model_version,
                "valuation_canonical_input": valuation_input_mode == "valuation_output.derived",
            },
            legacy_presentation_fields=(
                "regime_refresh_reason",
                "regime_summary_auto",
                "regime_change_log",
            ),
        )

    def _fx_location_score(self, price_gap: float) -> float:
        if price_gap >= self.config.mispricing_exit_threshold:
            return 1.0
        if price_gap >= -self.config.regime_fx_sanity_buffer:
            return 0.45
        return 0.0

    def _ambiguity_flags(
        self,
        *,
        regime_state: RegimeState,
        regime_confidence: float,
    ) -> tuple[str, ...]:
        flags: list[str] = []
        if regime_state == RegimeState.NEUTRAL:
            flags.append("neutral_regime_band")
        if self.config.regime_invalid_threshold <= regime_confidence < self.config.regime_favorable_threshold:
            flags.append("confidence_between_invalid_and_favorable_thresholds")
        return tuple(flags)

    def _insufficiency_flags(
        self,
        *,
        event_driver_pack: EventDriverPack,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> tuple[str, ...]:
        flags: list[str] = []
        if event_driver_pack.evidence_contract is None:
            flags.append("m1_evidence_contract_missing")
        else:
            flags.extend(f"m1:{flag}" for flag in event_driver_pack.evidence_contract.uncertainty_flags)
        if valuation_output.availability_status != "derived":
            flags.append("valuation_output_not_derived")
        if valuation_output.fallback_applied:
            flags.append("valuation_output_fallback_applied")
        if not self.config.enable_regime_layer:
            flags.append("regime_layer_disabled_fallback")
        return tuple(flags)

    @staticmethod
    def _canonical_valuation_reference(
        *,
        context: CanonicalMarketContext,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> tuple[float, str]:
        if (
            valuation_output.availability_status == "derived"
            and valuation_output.fair_value_estimate is not None
        ):
            return float(valuation_output.fair_value_estimate), "valuation_output.derived"
        return context.research_snapshot.eurusd_spot, "spot_fallback_non_derived_valuation"

    def _conflict_flags(
        self,
        *,
        policy_score: float,
        curve_score: float,
        long_end_score: float,
        fx_location_score: float,
    ) -> tuple[str, ...]:
        flags: list[str] = []
        component_scores = (policy_score, curve_score, long_end_score, fx_location_score)
        if any(score >= 0.60 for score in component_scores) and any(score <= 0.35 for score in component_scores):
            flags.append("component_score_dispersion")
        return tuple(flags)

    def _regime_state(
        self,
        *,
        policy_score: float,
        curve_score: float,
        macro_score: float,
        price_gap: float,
        regime_confidence: float,
    ) -> RegimeState:
        if (
            policy_score < 0.30
            and macro_score < 0.35
            and regime_confidence < self.config.regime_invalid_threshold
        ):
            return RegimeState.SHORT_EUR_INVALID
        if (
            regime_confidence < self.config.regime_invalid_threshold
            and price_gap < -self.config.regime_fx_sanity_buffer
            and curve_score < 0.25
        ):
            return RegimeState.SHORT_EUR_INVALID
        if regime_confidence >= self.config.regime_favorable_threshold:
            return RegimeState.SHORT_EUR_FAVORABLE
        return RegimeState.NEUTRAL

    def _break_conditions(self) -> tuple[str, ...]:
        return (
            "Front-end policy differential stops favoring USD over EUR.",
            "Curve and long-end confirmation stop supporting relative US resilience.",
            "EUR/USD moves into a deeply undervalued location versus research fair value.",
        )

    def _refresh_reason(
        self,
        *,
        regime_state: RegimeState,
        policy_score: float,
        curve_score: float,
        macro_score: float,
        price_gap: float,
    ) -> str:
        if not self.config.enable_regime_layer:
            return "Regime layer is disabled, so the workflow is falling back to the conservative default path."
        if regime_state == RegimeState.SHORT_EUR_FAVORABLE:
            return (
                "Research-layer policy, curve, and macro confirmation still point to a "
                "persistent short EUR regime."
            )
        if regime_state == RegimeState.SHORT_EUR_INVALID:
            return (
                "Research-layer evidence no longer supports the higher-level short EUR "
                "regime with sufficient confidence."
            )
        return (
            "The higher-level short EUR regime is no longer strong enough for favorable "
            f"classification, but it is not invalidated. price_gap={price_gap:.4f}; "
            f"policy={policy_score:.2f}; curve={curve_score:.2f}; macro={macro_score:.2f}."
        )
