from __future__ import annotations

from datetime import timedelta

from .config import WorkflowConfig
from .domain import (
    EpisodePermissionSurface,
    CanonicalMarketContext,
    EpisodeSnapshot,
    EpisodeState,
    EpisodeStatus,
    EventDriverPack,
    RatesRelativeFairValueOutput,
    RegimeDecision,
    RegimeState,
)


_STATE_SEQUENCE = [
    EpisodeState.EPISODE_IDLE,
    EpisodeState.EVENT_SHOCK,
    EpisodeState.POLICY_REPRICING_START,
    EpisodeState.MISPRICING_WINDOW,
    EpisodeState.REPRICING_CONFIRMATION,
]
_ACTIVE_STATES = {
    EpisodeState.EVENT_SHOCK,
    EpisodeState.POLICY_REPRICING_START,
    EpisodeState.MISPRICING_WINDOW,
    EpisodeState.REPRICING_CONFIRMATION,
}
_TICKETABLE_STATES = {
    EpisodeState.MISPRICING_WINDOW,
    EpisodeState.REPRICING_CONFIRMATION,
}
_DRAFTABLE_STATES = _ACTIVE_STATES

_ALLOWED_TRANSITIONS = {
    EpisodeState.EPISODE_IDLE: {
        EpisodeState.EVENT_SHOCK,
        EpisodeState.POLICY_REPRICING_START,
        EpisodeState.EPISODE_INVALIDATED,
    },
    EpisodeState.EVENT_SHOCK: {
        EpisodeState.POLICY_REPRICING_START,
        EpisodeState.EPISODE_EXHAUSTED,
        EpisodeState.EPISODE_INVALIDATED,
    },
    EpisodeState.POLICY_REPRICING_START: {
        EpisodeState.MISPRICING_WINDOW,
        EpisodeState.REPRICING_CONFIRMATION,
        EpisodeState.EPISODE_EXHAUSTED,
        EpisodeState.EPISODE_INVALIDATED,
    },
    EpisodeState.MISPRICING_WINDOW: {
        EpisodeState.REPRICING_CONFIRMATION,
        EpisodeState.EPISODE_EXHAUSTED,
        EpisodeState.EPISODE_INVALIDATED,
    },
    EpisodeState.REPRICING_CONFIRMATION: {
        EpisodeState.EPISODE_EXHAUSTED,
        EpisodeState.EPISODE_INVALIDATED,
    },
    EpisodeState.EPISODE_EXHAUSTED: {
        EpisodeState.EVENT_SHOCK,
        EpisodeState.POLICY_REPRICING_START,
        EpisodeState.MISPRICING_WINDOW,
        EpisodeState.REPRICING_CONFIRMATION,
    },
    EpisodeState.EPISODE_INVALIDATED: {
        EpisodeState.EPISODE_IDLE,
        EpisodeState.EVENT_SHOCK,
    },
}


def _status_for_state(state: EpisodeState) -> EpisodeStatus:
    mapping = {
        EpisodeState.EPISODE_IDLE: EpisodeStatus.IDLE,
        EpisodeState.EVENT_SHOCK: EpisodeStatus.WEAKEN,
        EpisodeState.POLICY_REPRICING_START: EpisodeStatus.CONFIRM,
        EpisodeState.MISPRICING_WINDOW: EpisodeStatus.CONFIRM,
        EpisodeState.REPRICING_CONFIRMATION: EpisodeStatus.CONFIRM,
        EpisodeState.EPISODE_EXHAUSTED: EpisodeStatus.WEAKEN,
        EpisodeState.EPISODE_INVALIDATED: EpisodeStatus.INVALIDATE,
    }
    return mapping[state]


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class EpisodeStateMachine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        regime_decision: RegimeDecision,
        valuation_output: RatesRelativeFairValueOutput,
        previous_state: EpisodeState | None = None,
    ) -> EpisodeSnapshot:
        research = context.research_snapshot
        as_of = research.as_of
        fair_value_estimate = self._canonical_valuation_reference(
            context=context,
            valuation_output=valuation_output,
        )
        price_gap = research.eurusd_spot - fair_value_estimate
        mispricing_large = price_gap >= self.config.mispricing_entry_threshold
        mispricing_medium = price_gap >= self.config.mispricing_exit_threshold
        driver_strength = event_driver_pack.driver_strength_score or 0.0
        regime_favorable = regime_decision.regime_state == RegimeState.SHORT_EUR_FAVORABLE

        invalidation_evidence = (
            regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID
            or research.front_end_policy_impulse_bp > 0.0
        )
        exhaustion_evidence = (
            price_gap <= self.config.mispricing_exit_threshold
            and driver_strength < 0.70
        ) or (
            driver_strength < 0.45
        )
        reseed_eligible = self._reseed_eligible(
            regime_decision=regime_decision,
            previous_state=previous_state,
            mispricing_medium=mispricing_medium,
            event_driver_pack=event_driver_pack,
            invalidation_evidence=invalidation_evidence,
        )

        inferred_state = self._infer_state(
            regime_decision=regime_decision,
            context=context,
            event_driver_pack=event_driver_pack,
            invalidation_evidence=invalidation_evidence,
            exhaustion_evidence=exhaustion_evidence,
            mispricing_large=mispricing_large,
            mispricing_medium=mispricing_medium,
        )
        state, transition_legal, transition_rule_applied = self._apply_transition_rules(
            inferred_state=inferred_state,
            previous_state=previous_state,
            reseed_eligible=reseed_eligible,
        )
        dominant_driver, dominant_driver_confidence = self._dominant_driver(event_driver_pack)
        episode_expiry_hint = as_of + timedelta(days=self._max_days_for_state(state))
        downstream_permission = self._downstream_permission(state)
        ticketable_state = downstream_permission.ticketable
        state_transition_reason = self._transition_reason(
            regime_decision=regime_decision,
            state=state,
            inferred_state=inferred_state,
            driver_pack=event_driver_pack,
            price_gap=price_gap,
            invalidation_evidence=invalidation_evidence,
            exhaustion_evidence=exhaustion_evidence,
            reseed_eligible=reseed_eligible,
            previous_state=previous_state,
            regime_favorable=regime_favorable,
            transition_rule_applied=transition_rule_applied,
        )
        version_prefix = "reseed" if reseed_eligible and previous_state == EpisodeState.EPISODE_EXHAUSTED else "episode"
        episode_version_id = f"{as_of:%Y%m%dT%H%M%SZ}-{version_prefix}-{state.value.lower()}"
        transition_log = (
            {
                "event_type": "episode_state_transition_log",
                "recorded_at": as_of,
                "previous_state": previous_state.value if previous_state else None,
                "inferred_state": inferred_state.value,
                "new_state": state.value,
                "reason": state_transition_reason,
                "transition_legal": transition_legal,
                "transition_rule_applied": transition_rule_applied,
                "reseed_eligible": reseed_eligible,
                "ticketable_state": ticketable_state,
                "downstream_permission": {
                    "observable": downstream_permission.observable,
                    "draftable": downstream_permission.draftable,
                    "ticketable": downstream_permission.ticketable,
                },
                "episode_parent_regime_id": regime_decision.regime_version_id,
                "reseed_event_type": "episode_reseed_log" if previous_state == EpisodeState.EPISODE_EXHAUSTED else None,
            },
        )
        reseed_reason = self._reseed_reason(
            reseed_eligible=reseed_eligible,
            regime_decision=regime_decision,
            mispricing_medium=mispricing_medium,
            event_driver_pack=event_driver_pack,
        )

        return EpisodeSnapshot(
            episode_state=state,
            episode_status=_status_for_state(state),
            dominant_driver=dominant_driver,
            dominant_driver_confidence=dominant_driver_confidence,
            episode_version_id=episode_version_id,
            episode_expiry_hint=episode_expiry_hint,
            state_transition_reason=state_transition_reason,
            episode_parent_regime_id=regime_decision.regime_version_id,
            state_transition_log=transition_log,
            episode_reseed_eligible=reseed_eligible,
            episode_reseed_reason=reseed_reason,
            override_applied=False,
            previous_state=previous_state,
            inferred_state=inferred_state,
            transition_legal=transition_legal,
            transition_rule_applied=transition_rule_applied,
            downstream_permission=downstream_permission,
            ticketable_state=ticketable_state,
        )

    def _infer_state(
        self,
        *,
        regime_decision: RegimeDecision,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        invalidation_evidence: bool,
        exhaustion_evidence: bool,
        mispricing_large: bool,
        mispricing_medium: bool,
    ) -> EpisodeState:
        research = context.research_snapshot
        driver_strength = event_driver_pack.driver_strength_score or 0.0
        front_end_strong = (event_driver_pack.front_end_policy_driver or 0.0) >= 0.60
        long_end_support = (event_driver_pack.long_end_relative_growth_driver or 0.0) >= 0.50
        curve_confirm = event_driver_pack.curve_confirmation_flag

        if invalidation_evidence:
            return EpisodeState.EPISODE_INVALIDATED
        if regime_decision.regime_state == RegimeState.NEUTRAL:
            return EpisodeState.EPISODE_IDLE
        if exhaustion_evidence:
            return EpisodeState.EPISODE_EXHAUSTED
        if (
            mispricing_medium
            and front_end_strong
            and curve_confirm
            and driver_strength >= 0.60
            and not mispricing_large
        ):
            return EpisodeState.REPRICING_CONFIRMATION
        if mispricing_large and front_end_strong and curve_confirm and driver_strength >= 0.65:
            return EpisodeState.MISPRICING_WINDOW
        if front_end_strong and (curve_confirm or long_end_support) and driver_strength >= 0.50:
            return EpisodeState.POLICY_REPRICING_START
        return EpisodeState.EPISODE_IDLE

    def _apply_transition_rules(
        self,
        *,
        inferred_state: EpisodeState,
        previous_state: EpisodeState | None,
        reseed_eligible: bool,
    ) -> tuple[EpisodeState, bool, str]:
        if previous_state is None:
            return inferred_state, True, "initial_inference"

        if inferred_state == previous_state:
            return inferred_state, True, "self_hold"
        if previous_state == EpisodeState.EPISODE_EXHAUSTED and inferred_state in _ACTIVE_STATES:
            if reseed_eligible:
                return inferred_state, True, "reseed_reopen"
            return EpisodeState.EPISODE_EXHAUSTED, False, "blocked_exhausted_reseed_required"
        if previous_state == EpisodeState.EPISODE_EXHAUSTED and inferred_state in {
            EpisodeState.EPISODE_IDLE,
            EpisodeState.EPISODE_INVALIDATED,
        }:
            return inferred_state, True, "allowed_terminal_transition"
        if previous_state == EpisodeState.EPISODE_INVALIDATED:
            if inferred_state in _ALLOWED_TRANSITIONS[previous_state]:
                return inferred_state, True, "allowed_transition"
            return EpisodeState.EPISODE_INVALIDATED, False, "blocked_from_invalidated"
        if inferred_state in _ALLOWED_TRANSITIONS[previous_state]:
            return inferred_state, True, "allowed_transition"

        if previous_state in _STATE_SEQUENCE and inferred_state in _STATE_SEQUENCE:
            previous_index = _STATE_SEQUENCE.index(previous_state)
            inferred_index = _STATE_SEQUENCE.index(inferred_state)
            if inferred_index > previous_index:
                return _STATE_SEQUENCE[previous_index + 1], True, "sequenced_progression_cap"
            return previous_state, False, "blocked_backward_transition"
        return inferred_state, True, "fallback_transition"

    @staticmethod
    def _downstream_permission(state: EpisodeState) -> EpisodePermissionSurface:
        return EpisodePermissionSurface(
            observable=True,
            draftable=state in _DRAFTABLE_STATES,
            ticketable=state in _TICKETABLE_STATES,
        )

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

    def _max_days_for_state(self, state: EpisodeState) -> int:
        if state == EpisodeState.EVENT_SHOCK:
            return self.config.event_shock_max_days
        if state == EpisodeState.POLICY_REPRICING_START:
            return self.config.repricing_start_max_days
        if state == EpisodeState.MISPRICING_WINDOW:
            return self.config.mispricing_window_max_days
        if state == EpisodeState.REPRICING_CONFIRMATION:
            return self.config.repricing_confirmation_max_days
        return self.config.default_ticket_validity_days

    def _reseed_eligible(
        self,
        *,
        regime_decision: RegimeDecision,
        previous_state: EpisodeState | None,
        mispricing_medium: bool,
        event_driver_pack: EventDriverPack,
        invalidation_evidence: bool,
    ) -> bool:
        if not self.config.enable_episode_reseed:
            return False
        if previous_state != EpisodeState.EPISODE_EXHAUSTED:
            return False
        if regime_decision.regime_state != RegimeState.SHORT_EUR_FAVORABLE:
            return False
        if invalidation_evidence:
            return False
        return mispricing_medium and (
            event_driver_pack.front_end_alignment or event_driver_pack.curve_confirmation_flag
        )

    def _reseed_reason(
        self,
        *,
        reseed_eligible: bool,
        regime_decision: RegimeDecision,
        mispricing_medium: bool,
        event_driver_pack: EventDriverPack,
    ) -> str | None:
        if not reseed_eligible:
            return None
        return (
            "A new episode can be opened because the higher-level regime remains favorable "
            f"({regime_decision.regime_state.value}), rates/curve alignment persists="
            f"{event_driver_pack.curve_confirmation_flag}, and the price-vs-signal gap has reopened="
            f"{mispricing_medium}."
        )

    def _transition_reason(
        self,
        *,
        regime_decision: RegimeDecision,
        state: EpisodeState,
        inferred_state: EpisodeState,
        driver_pack: EventDriverPack,
        price_gap: float,
        invalidation_evidence: bool,
        exhaustion_evidence: bool,
        reseed_eligible: bool,
        previous_state: EpisodeState | None,
        regime_favorable: bool,
        transition_rule_applied: str,
    ) -> str:
        if transition_rule_applied == "blocked_exhausted_reseed_required":
            return (
                "Attempted exhausted-to-active revival was blocked because explicit reseed conditions "
                f"were not met. inferred_state={inferred_state.value}."
            )
        if transition_rule_applied == "blocked_backward_transition":
            return (
                "Episode state could not move backward to an earlier stage, so the previous state was retained."
            )
        if transition_rule_applied == "sequenced_progression_cap":
            return (
                "State progression was capped to the next legal episode stage instead of skipping ahead."
            )
        if state == EpisodeState.EPISODE_INVALIDATED:
            if regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID:
                return "The higher-level short EUR regime is invalid, so the current episode must be invalidated."
            return "Front-end repricing evidence reversed against the current short EUR episode."
        if state == EpisodeState.EPISODE_EXHAUSTED:
            if exhaustion_evidence:
                return "The current mispricing window has largely closed, so the active episode is exhausted."
            return "The tradable episode no longer has enough live opportunity to remain active."
        if state == EpisodeState.EPISODE_IDLE:
            if regime_decision.regime_state == RegimeState.NEUTRAL:
                return "The higher-level regime is neutral, so no active short EUR episode is open."
            return "The regime may still exist, but no fresh episode window is active right now."
        if state == EpisodeState.EVENT_SHOCK:
            if reseed_eligible and previous_state == EpisodeState.EPISODE_EXHAUSTED:
                return "A fresh shock-like setup is reopening under the same favorable regime after the prior episode exhausted."
            return "A catalyst is active, but the episode is still in the initial shock phase."
        if state == EpisodeState.POLICY_REPRICING_START:
            return "Policy and/or curve repricing has started to align with the short EUR episode."
        if state == EpisodeState.MISPRICING_WINDOW:
            prefix = "A reseeded episode has reopened. " if reseed_eligible else ""
            return (
                prefix
                + "Rates and curve drivers are aligned while EUR/USD still shows a material price-vs-signal gap "
                f"of {price_gap:.4f} under regime_favorable={regime_favorable}."
            )
        if state == EpisodeState.REPRICING_CONFIRMATION:
            return "Drivers remain aligned and price has started to confirm the short EUR episode."
        if invalidation_evidence:
            return "The episode was invalidated."
        return driver_pack.driver_snapshot_summary

    @staticmethod
    def _canonical_valuation_reference(
        *,
        context: CanonicalMarketContext,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> float:
        if (
            valuation_output.availability_status == "derived"
            and valuation_output.fair_value_estimate is not None
        ):
            return float(valuation_output.fair_value_estimate)
        return context.research_snapshot.eurusd_spot


ThesisStateMachine = EpisodeStateMachine
