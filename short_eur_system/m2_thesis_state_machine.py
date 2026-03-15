from __future__ import annotations

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, EventDriverPack, ThesisSnapshot, ThesisState


class ThesisStateMachine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        previous_state: ThesisState = ThesisState.NEUTRAL,
    ) -> ThesisSnapshot:
        invalidation_flag = (
            context.research_snapshot.event_bias >= self.config.invalidation_event_bias_threshold
            or event_driver_pack.front_end_spread_impulse_bp > 0
        )

        rationale: list[str] = []
        if invalidation_flag:
            state = ThesisState.INVALIDATED
            rationale.append("Event bias or front-end repricing reversed against the short EUR thesis.")
        elif context.research_stale:
            state = ThesisState.MONITORING
            rationale.append("Research snapshot is stale; keep the thesis in monitoring mode.")
        elif (
            event_driver_pack.euro_bearish_score
            >= self.config.thesis_conviction_score_threshold
            and event_driver_pack.front_end_alignment
            and event_driver_pack.curve_confirmation
            and event_driver_pack.event_window_active
        ):
            state = ThesisState.CONVICTION_SHORT
            rationale.append("Drivers are aligned and confirmed across front-end and curve signals.")
        elif (
            event_driver_pack.euro_bearish_score
            >= self.config.thesis_active_score_threshold
            and event_driver_pack.front_end_alignment
        ):
            state = ThesisState.ACTIVE_SHORT
            rationale.append("Short EUR thesis is active but still awaiting full confirmation.")
        elif event_driver_pack.event_window_active:
            state = ThesisState.MONITORING
            rationale.append("Event risk exists, but confirmation is not strong enough yet.")
        else:
            state = ThesisState.NEUTRAL
            rationale.append("No active event-driven short EUR setup is present.")

        return ThesisSnapshot(
            state=state,
            previous_state=previous_state,
            conviction_score=event_driver_pack.euro_bearish_score,
            invalidation_flag=invalidation_flag,
            rationale=tuple(rationale),
        )
