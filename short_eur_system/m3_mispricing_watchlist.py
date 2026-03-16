from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    AlignmentState,
    CanonicalMarketContext,
    DivergenceState,
    EpisodeSnapshot,
    EpisodeState,
    EpisodeStatus,
    EventDriverPack,
    IVState,
    RegimeDecision,
    RegimeState,
    WatchlistItem,
    WatchlistStatus,
)
from .runtime_errors import WorkflowRuntimeError


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class MispricingWatchlistEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
    ) -> WatchlistItem:
        research = context.research_snapshot
        if research.data_mode == "live" and research.eurusd_implied_vol_pct is None:
            raise WorkflowRuntimeError(
                module_name="M3 Mispricing & Watchlist Engine",
                source_tag="LSEG",
                error_code="M0_REQUIRED_SIGNAL_FIELD_MISSING",
                error_message="Live IV is required before M3 can classify watchlist IV semantics.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "fetch_mode": research.data_mode,
                    "reason": "live IV missing at M3 boundary",
                },
            )
        fair_value_proxy = research.fair_value_estimate
        price_vs_signal_gap = research.eurusd_spot - fair_value_proxy

        regime_alignment_state = self._regime_alignment_state(regime_decision)
        episode_alignment_state = self._episode_alignment_state(event_driver_pack, episode_snapshot)
        divergence_state = self._divergence_state(price_vs_signal_gap)
        iv_state = self._iv_state(research, event_driver_pack)
        mispricing_score = self._mispricing_score(
            regime_alignment_state=regime_alignment_state,
            episode_alignment_state=episode_alignment_state,
            divergence_state=divergence_state,
            iv_state=iv_state,
        )
        watchlist_status = self._watchlist_status(
            regime_decision=regime_decision,
            episode_snapshot=episode_snapshot,
            regime_alignment_state=regime_alignment_state,
            episode_alignment_state=episode_alignment_state,
            divergence_state=divergence_state,
            iv_state=iv_state,
        )
        watchlist_status, window_decay_reason = self._apply_decay_and_exit_rules(
            regime_decision=regime_decision,
            episode_snapshot=episode_snapshot,
            divergence_state=divergence_state,
            watchlist_status=watchlist_status,
        )
        window_reseed_flag = (
            episode_snapshot.episode_reseed_eligible
            and episode_snapshot.previous_state == EpisodeState.EPISODE_EXHAUSTED
            and watchlist_status != WatchlistStatus.OFF
        )
        entry_reference_zone_research = self._entry_reference_zone(
            spot=research.eurusd_spot,
            fair_value_proxy=fair_value_proxy,
            status=watchlist_status,
        )
        watchlist_time_decay = self._time_decay_rule(watchlist_status)
        window_generation_reason = self._window_generation_reason(
            regime_decision=regime_decision,
            episode_snapshot=episode_snapshot,
            divergence_state=divergence_state,
            window_reseed_flag=window_reseed_flag,
            watchlist_status=watchlist_status,
        )
        watchlist_note_auto = (
            f"RegimeAlignment={regime_alignment_state.value}; "
            f"EpisodeAlignment={episode_alignment_state.value}; "
            f"Divergence={divergence_state.value}; IV={iv_state.value}; "
            f"Watchlist={watchlist_status.value}."
        )

        reasons = [
            f"Fair value proxy={fair_value_proxy:.4f}; gap={price_vs_signal_gap:.4f}.",
            f"Mispricing score={mispricing_score:.2f}.",
            watchlist_time_decay,
        ]
        if window_generation_reason:
            reasons.append(f"window_generation_reason={window_generation_reason}")
        if window_decay_reason:
            reasons.append(f"window_decay_reason={window_decay_reason}")
        if context.basis_deviation_flag:
            reasons.append("Execution basis deviation remains a downstream caution for later gatekeeping.")

        return WatchlistItem(
            fair_value_proxy=fair_value_proxy,
            price_vs_signal_gap=price_vs_signal_gap,
            mispricing_score=mispricing_score,
            mispricing_entry_threshold=self.config.mispricing_entry_threshold,
            mispricing_exit_threshold=self.config.mispricing_exit_threshold,
            watchlist_time_decay=watchlist_time_decay,
            watchlist_status=watchlist_status,
            entry_reference_zone_research=entry_reference_zone_research,
            watchlist_note_auto=watchlist_note_auto,
            regime_alignment_state=regime_alignment_state,
            episode_alignment_state=episode_alignment_state,
            divergence_state=divergence_state,
            iv_state=iv_state,
            window_generation_reason=window_generation_reason,
            window_decay_reason=window_decay_reason,
            window_reseed_flag=window_reseed_flag,
            reasons=tuple(reasons),
        )

    def _regime_alignment_state(self, regime_decision: RegimeDecision) -> AlignmentState:
        if regime_decision.regime_state == RegimeState.SHORT_EUR_FAVORABLE:
            return AlignmentState.ALIGNED
        if regime_decision.regime_state == RegimeState.NEUTRAL:
            return AlignmentState.MIXED
        return AlignmentState.NOT_ALIGNED

    def _episode_alignment_state(
        self,
        event_driver_pack: EventDriverPack,
        episode_snapshot: EpisodeSnapshot,
    ) -> AlignmentState:
        if episode_snapshot.episode_status == EpisodeStatus.INVALIDATE or episode_snapshot.episode_state in {
            EpisodeState.EPISODE_EXHAUSTED,
            EpisodeState.EPISODE_INVALIDATED,
            EpisodeState.EPISODE_IDLE,
        }:
            return AlignmentState.NOT_ALIGNED
        if (
            (event_driver_pack.front_end_policy_driver or 0.0) >= 0.55
            and event_driver_pack.curve_confirmation_flag
            and (event_driver_pack.long_end_relative_growth_driver or 0.0) >= 0.45
        ):
            return AlignmentState.ALIGNED
        if (
            (event_driver_pack.front_end_policy_driver or 0.0) >= 0.35
            or event_driver_pack.curve_confirmation_flag
            or (event_driver_pack.long_end_relative_growth_driver or 0.0) >= 0.35
        ):
            return AlignmentState.MIXED
        return AlignmentState.NOT_ALIGNED

    def _divergence_state(self, price_vs_signal_gap: float) -> DivergenceState:
        if price_vs_signal_gap >= self.config.mispricing_entry_threshold:
            return DivergenceState.LARGE
        if price_vs_signal_gap >= self.config.mispricing_exit_threshold:
            return DivergenceState.MEDIUM
        return DivergenceState.SMALL

    def _iv_state(
        self,
        research,
        event_driver_pack: EventDriverPack,
    ) -> IVState:
        if event_driver_pack.iv_complacency_flag:
            return IVState.SUPPORT
        if research.eurusd_implied_vol_pct is None:
            return IVState.NEUTRAL
        iv_ceiling = max(
            self.config.iv_complacency_threshold_pct,
            research.eurusd_realized_vol_pct * self.config.iv_support_multiple,
        )
        if research.eurusd_implied_vol_pct <= iv_ceiling * 1.2:
            return IVState.NEUTRAL
        return IVState.NO_SUPPORT

    def _mispricing_score(
        self,
        *,
        regime_alignment_state: AlignmentState,
        episode_alignment_state: AlignmentState,
        divergence_state: DivergenceState,
        iv_state: IVState,
    ) -> float:
        regime_score = {
            AlignmentState.ALIGNED: 1.0,
            AlignmentState.MIXED: 0.45,
            AlignmentState.NOT_ALIGNED: 0.0,
        }[regime_alignment_state]
        episode_score = {
            AlignmentState.ALIGNED: 1.0,
            AlignmentState.MIXED: 0.50,
            AlignmentState.NOT_ALIGNED: 0.0,
        }[episode_alignment_state]
        divergence_score = {
            DivergenceState.LARGE: 1.0,
            DivergenceState.MEDIUM: 0.60,
            DivergenceState.SMALL: 0.20,
        }[divergence_state]
        iv_score = {
            IVState.SUPPORT: 1.0,
            IVState.NEUTRAL: 0.50,
            IVState.NO_SUPPORT: 0.10,
        }[iv_state]
        return _clamp(
            (0.30 * regime_score)
            + (0.30 * episode_score)
            + (0.30 * divergence_score)
            + (0.10 * iv_score)
        )

    def _watchlist_status(
        self,
        *,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        regime_alignment_state: AlignmentState,
        episode_alignment_state: AlignmentState,
        divergence_state: DivergenceState,
        iv_state: IVState,
    ) -> WatchlistStatus:
        if regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID:
            return WatchlistStatus.OFF
        if episode_snapshot.episode_state in {EpisodeState.EPISODE_INVALIDATED, EpisodeState.EPISODE_IDLE}:
            return WatchlistStatus.OFF
        if episode_snapshot.episode_expiry_hint < episode_snapshot.state_transition_log[-1]["recorded_at"]:
            return WatchlistStatus.OFF
        if regime_alignment_state == AlignmentState.NOT_ALIGNED:
            return WatchlistStatus.OFF
        if episode_alignment_state == AlignmentState.NOT_ALIGNED:
            return WatchlistStatus.OFF

        if regime_alignment_state == AlignmentState.ALIGNED and episode_alignment_state == AlignmentState.ALIGNED:
            if (
                episode_snapshot.episode_state == EpisodeState.MISPRICING_WINDOW
                and divergence_state == DivergenceState.LARGE
                and iv_state in {IVState.SUPPORT, IVState.NEUTRAL}
            ):
                return WatchlistStatus.HIGH_PRIORITY
            if divergence_state in {DivergenceState.MEDIUM, DivergenceState.LARGE}:
                return WatchlistStatus.ON
            if divergence_state == DivergenceState.SMALL and iv_state == IVState.SUPPORT:
                return WatchlistStatus.ON
            return WatchlistStatus.OFF

        if regime_alignment_state != AlignmentState.NOT_ALIGNED and divergence_state == DivergenceState.LARGE:
            return WatchlistStatus.ON
        if regime_decision.regime_state == RegimeState.NEUTRAL and divergence_state == DivergenceState.MEDIUM:
            return WatchlistStatus.ON
        return WatchlistStatus.OFF

    def _apply_decay_and_exit_rules(
        self,
        *,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        divergence_state: DivergenceState,
        watchlist_status: WatchlistStatus,
    ) -> tuple[WatchlistStatus, str | None]:
        if regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID:
            return WatchlistStatus.OFF, "regime_invalid"
        if episode_snapshot.episode_state in {EpisodeState.EPISODE_EXHAUSTED, EpisodeState.EPISODE_INVALIDATED}:
            return WatchlistStatus.OFF, "episode_closed"
        if episode_snapshot.episode_expiry_hint < episode_snapshot.state_transition_log[-1]["recorded_at"]:
            return WatchlistStatus.OFF, "episode_expired"
        if (
            episode_snapshot.episode_state == EpisodeState.REPRICING_CONFIRMATION
            and watchlist_status == WatchlistStatus.HIGH_PRIORITY
        ):
            return WatchlistStatus.ON, "window_confirming"
        if divergence_state == DivergenceState.SMALL and watchlist_status == WatchlistStatus.ON:
            return WatchlistStatus.OFF, "divergence_compressed"
        return watchlist_status, None

    def _entry_reference_zone(
        self,
        *,
        spot: float,
        fair_value_proxy: float,
        status: WatchlistStatus,
    ) -> dict[str, float] | None:
        if status == WatchlistStatus.OFF:
            return None

        gap = max(spot - fair_value_proxy, 0.0)
        if status == WatchlistStatus.ON:
            return {
                "low": round(spot - max(gap * 0.60, self.config.starter_entry_half_width), 6),
                "high": round(spot + self.config.overlap_entry_buffer, 6),
            }
        return {
            "low": round(spot - max(gap * 0.35, self.config.medium_deviation_entry_half_width), 6),
            "high": round(spot + self.config.overlap_entry_buffer, 6),
        }

    def _time_decay_rule(self, status: WatchlistStatus) -> str:
        if status == WatchlistStatus.HIGH_PRIORITY:
            return (
                f"high_priority may persist for at most {self.config.watchlist_high_priority_max_days} trading days "
                "before decaying to on, or to off if the episode weakens."
            )
        if status == WatchlistStatus.ON:
            return (
                f"on may persist for at most {self.config.watchlist_on_max_days} trading days "
                "before decaying to off if divergence does not expand."
            )
        return "off remains off until a new regime-aware mispricing window is detected."

    def _window_generation_reason(
        self,
        *,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        divergence_state: DivergenceState,
        window_reseed_flag: bool,
        watchlist_status: WatchlistStatus,
    ) -> str | None:
        if watchlist_status == WatchlistStatus.OFF:
            return None
        if window_reseed_flag:
            return (
                "A new watchlist window was reopened because the same favorable regime persisted "
                "after the prior episode exhausted."
            )
        return (
            f"Regime={regime_decision.regime_state.value}; "
            f"episode_state={episode_snapshot.episode_state.value}; "
            f"divergence_state={divergence_state.value}."
        )
