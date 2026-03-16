from __future__ import annotations

from datetime import timedelta

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, EventDriverPack, RegimeDecision, RegimeState


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class RegimeLayerEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
    ) -> RegimeDecision:
        research = context.research_snapshot
        as_of = research.as_of
        price_gap = research.eurusd_spot - research.fair_value_estimate

        policy_score = event_driver_pack.front_end_policy_driver or 0.0
        curve_score = event_driver_pack.curve_confirmation_driver or 0.0
        macro_score = max(
            event_driver_pack.long_end_relative_growth_driver or 0.0,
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
            research_event_bias=research.event_bias,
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
        )

    def _fx_location_score(self, price_gap: float) -> float:
        if price_gap >= self.config.mispricing_exit_threshold:
            return 1.0
        if price_gap >= -self.config.regime_fx_sanity_buffer:
            return 0.45
        return 0.0

    def _regime_state(
        self,
        *,
        research_event_bias: float,
        policy_score: float,
        curve_score: float,
        macro_score: float,
        price_gap: float,
        regime_confidence: float,
    ) -> RegimeState:
        if (
            research_event_bias >= self.config.invalidation_event_bias_threshold
            and policy_score < 0.30
            and macro_score < 0.35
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
            return "Regime layer is disabled, so the workflow is falling back to the v1 event-driven path."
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
