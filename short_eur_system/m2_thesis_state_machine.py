from __future__ import annotations

from datetime import timedelta

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    EventDriverPack,
    ThesisSnapshot,
    ThesisState,
    ThesisStatus,
)


_STATE_SEQUENCE = [
    ThesisState.EVENT_SHOCK,
    ThesisState.POLICY_OVERSHOOT,
    ThesisState.REPRICING_START,
    ThesisState.MISPRICING_WINDOW,
    ThesisState.REPRICING_CONFIRMATION,
]

_ALLOWED_TRANSITIONS = {
    ThesisState.EVENT_SHOCK: {
        ThesisState.POLICY_OVERSHOOT,
        ThesisState.THESIS_INVALIDATED,
    },
    ThesisState.POLICY_OVERSHOOT: {
        ThesisState.REPRICING_START,
        ThesisState.THESIS_EXHAUSTED,
        ThesisState.THESIS_INVALIDATED,
    },
    ThesisState.REPRICING_START: {
        ThesisState.MISPRICING_WINDOW,
        ThesisState.THESIS_EXHAUSTED,
        ThesisState.THESIS_INVALIDATED,
    },
    ThesisState.MISPRICING_WINDOW: {
        ThesisState.REPRICING_CONFIRMATION,
        ThesisState.THESIS_EXHAUSTED,
        ThesisState.THESIS_INVALIDATED,
    },
    ThesisState.REPRICING_CONFIRMATION: {
        ThesisState.THESIS_EXHAUSTED,
        ThesisState.THESIS_INVALIDATED,
    },
    ThesisState.THESIS_EXHAUSTED: {ThesisState.EVENT_SHOCK},
    ThesisState.THESIS_INVALIDATED: {ThesisState.EVENT_SHOCK},
}


def _state_status(state: ThesisState) -> ThesisStatus:
    mapping = {
        ThesisState.EVENT_SHOCK: ThesisStatus.WEAKEN,
        ThesisState.POLICY_OVERSHOOT: ThesisStatus.CONFIRM,
        ThesisState.REPRICING_START: ThesisStatus.CONFIRM,
        ThesisState.MISPRICING_WINDOW: ThesisStatus.CONFIRM,
        ThesisState.REPRICING_CONFIRMATION: ThesisStatus.CONFIRM,
        ThesisState.THESIS_EXHAUSTED: ThesisStatus.WEAKEN,
        ThesisState.THESIS_INVALIDATED: ThesisStatus.INVALIDATE,
    }
    return mapping[state]


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class ThesisStateMachine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        previous_state: ThesisState | None = None,
    ) -> ThesisSnapshot:
        research = context.research_snapshot
        as_of = research.as_of
        price_gap = research.eurusd_spot - research.fair_value_estimate
        mispricing_large = price_gap >= self.config.mispricing_entry_threshold
        mispricing_medium = price_gap >= self.config.mispricing_exit_threshold
        driver_strength = event_driver_pack.driver_strength_score or 0.0

        invalidation_evidence = (
            research.event_bias >= self.config.invalidation_event_bias_threshold
            or research.front_end_policy_impulse_bp > 0.0
        )
        exhaustion_evidence = (
            price_gap <= self.config.mispricing_exit_threshold
            and driver_strength < 0.70
        ) or (
            not event_driver_pack.event_window_active and driver_strength < 0.45
        )

        inferred_state = self._infer_state(
            context=context,
            event_driver_pack=event_driver_pack,
            invalidation_evidence=invalidation_evidence,
            exhaustion_evidence=exhaustion_evidence,
            mispricing_large=mispricing_large,
            mispricing_medium=mispricing_medium,
        )
        state = self._apply_transition_rules(
            inferred_state=inferred_state,
            previous_state=previous_state,
            event_window_active=event_driver_pack.event_window_active,
            event_bias=research.event_bias,
        )
        dominant_driver, dominant_driver_confidence = self._dominant_driver(event_driver_pack)
        thesis_expiry_hint = as_of + timedelta(days=self._max_days_for_state(state))
        state_transition_reason = self._transition_reason(
            state=state,
            driver_pack=event_driver_pack,
            price_gap=price_gap,
            invalidation_evidence=invalidation_evidence,
            exhaustion_evidence=exhaustion_evidence,
        )
        thesis_version_id = f"{as_of:%Y%m%dT%H%M%SZ}-{state.value.lower()}"
        transition_log = (
            {
                "recorded_at": as_of,
                "previous_state": previous_state.value if previous_state else None,
                "new_state": state.value,
                "reason": state_transition_reason,
            },
        )

        return ThesisSnapshot(
            thesis_state=state,
            thesis_status=_state_status(state),
            dominant_driver=dominant_driver,
            dominant_driver_confidence=dominant_driver_confidence,
            next_catalyst=research.event_name,
            thesis_version_id=thesis_version_id,
            thesis_expiry_hint=thesis_expiry_hint,
            state_transition_reason=state_transition_reason,
            state_transition_log=transition_log,
            override_applied=False,
            previous_state=previous_state,
        )

    def _infer_state(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        invalidation_evidence: bool,
        exhaustion_evidence: bool,
        mispricing_large: bool,
        mispricing_medium: bool,
    ) -> ThesisState:
        research = context.research_snapshot
        driver_strength = event_driver_pack.driver_strength_score or 0.0
        front_end_strong = (event_driver_pack.front_end_policy_driver or 0.0) >= 0.60
        long_end_support = (event_driver_pack.long_end_relative_growth_driver or 0.0) >= 0.50
        curve_confirm = event_driver_pack.curve_confirmation_flag

        if invalidation_evidence:
            return ThesisState.THESIS_INVALIDATED
        if exhaustion_evidence:
            return ThesisState.THESIS_EXHAUSTED
        if (
            mispricing_medium
            and front_end_strong
            and curve_confirm
            and driver_strength >= 0.60
            and not mispricing_large
        ):
            return ThesisState.REPRICING_CONFIRMATION
        if mispricing_large and front_end_strong and curve_confirm and driver_strength >= 0.65:
            return ThesisState.MISPRICING_WINDOW
        if front_end_strong and (curve_confirm or long_end_support) and driver_strength >= 0.50:
            return ThesisState.REPRICING_START
        if research.event_bias <= -0.30 and event_driver_pack.event_window_active:
            return ThesisState.POLICY_OVERSHOOT
        return ThesisState.EVENT_SHOCK

    def _apply_transition_rules(
        self,
        inferred_state: ThesisState,
        previous_state: ThesisState | None,
        event_window_active: bool,
        event_bias: float,
    ) -> ThesisState:
        if previous_state is None:
            return inferred_state

        if previous_state in {ThesisState.THESIS_EXHAUSTED, ThesisState.THESIS_INVALIDATED}:
            if (
                inferred_state == ThesisState.EVENT_SHOCK
                and event_window_active
                and abs(event_bias) >= 0.50
            ):
                return ThesisState.EVENT_SHOCK
            return previous_state

        if inferred_state == previous_state:
            return inferred_state
        if inferred_state in _ALLOWED_TRANSITIONS[previous_state]:
            return inferred_state
        if inferred_state == ThesisState.THESIS_INVALIDATED:
            return ThesisState.THESIS_INVALIDATED
        if inferred_state == ThesisState.THESIS_EXHAUSTED and ThesisState.THESIS_EXHAUSTED in _ALLOWED_TRANSITIONS[previous_state]:
            return ThesisState.THESIS_EXHAUSTED

        previous_index = _STATE_SEQUENCE.index(previous_state)
        inferred_index = _STATE_SEQUENCE.index(inferred_state)
        if inferred_index > previous_index:
            return _STATE_SEQUENCE[previous_index + 1]
        return previous_state

    def _dominant_driver(self, event_driver_pack: EventDriverPack) -> tuple[str | None, float | None]:
        driver_map = {
            "front_end_policy_driver": event_driver_pack.front_end_policy_driver,
            "curve_confirmation_driver": event_driver_pack.curve_confirmation_driver,
            "long_end_relative_growth_driver": event_driver_pack.long_end_relative_growth_driver,
            "volatility_complacency_driver": event_driver_pack.volatility_complacency_driver,
        }
        dominant_driver = max(driver_map, key=lambda key: driver_map[key] or 0.0)
        dominant_confidence = _clamp(driver_map[dominant_driver] or 0.0)
        return dominant_driver, dominant_confidence

    def _max_days_for_state(self, state: ThesisState) -> int:
        if state == ThesisState.EVENT_SHOCK:
            return self.config.event_shock_max_days
        if state == ThesisState.POLICY_OVERSHOOT:
            return self.config.policy_overshoot_max_days
        if state == ThesisState.REPRICING_START:
            return self.config.repricing_start_max_days
        if state == ThesisState.MISPRICING_WINDOW:
            return self.config.mispricing_window_max_days
        if state == ThesisState.REPRICING_CONFIRMATION:
            return self.config.repricing_confirmation_max_days
        return 30

    def _transition_reason(
        self,
        state: ThesisState,
        driver_pack: EventDriverPack,
        price_gap: float,
        invalidation_evidence: bool,
        exhaustion_evidence: bool,
    ) -> str:
        if state == ThesisState.THESIS_INVALIDATED:
            return "Core event bias or front-end repricing reversed against the short EUR thesis."
        if state == ThesisState.THESIS_EXHAUSTED:
            if exhaustion_evidence:
                return "Price-vs-signal gap is no longer wide enough to justify a live thesis window."
            return "The event window no longer supports a fresh short EUR opportunity."
        if state == ThesisState.EVENT_SHOCK:
            return "A catalyst is active, but the market is still in the shock phase and not yet interpretable."
        if state == ThesisState.POLICY_OVERSHOOT:
            return "Event shock has become interpretable as policy overshoot, but repricing is not yet broad enough."
        if state == ThesisState.REPRICING_START:
            return "Front-end repricing is underway and at least one longer-end confirmation driver is cooperating."
        if state == ThesisState.MISPRICING_WINDOW:
            return (
                "Rates and curve drivers have repriced while EUR/USD still shows a material price-vs-signal gap "
                f"of {price_gap:.4f}."
            )
        if state == ThesisState.REPRICING_CONFIRMATION:
            return (
                "Drivers remain aligned and the price-vs-signal gap is compressing, indicating repricing confirmation."
            )
        if invalidation_evidence:
            return "The thesis was invalidated by a reversal in event interpretation."
        return driver_pack.driver_snapshot_summary
