from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    AlignmentState,
    CanonicalMarketContext,
    DivergenceState,
    EventDriverPack,
    IVState,
    ThesisSnapshot,
    ThesisState,
    ThesisStatus,
    WatchlistItem,
    WatchlistStatus,
)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class MispricingWatchlistEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        event_driver_pack: EventDriverPack,
        thesis_snapshot: ThesisSnapshot,
    ) -> WatchlistItem:
        research = context.research_snapshot
        fair_value_proxy = research.fair_value_estimate
        price_vs_signal_gap = research.eurusd_spot - fair_value_proxy

        alignment_state = self._alignment_state(event_driver_pack, thesis_snapshot)
        divergence_state = self._divergence_state(price_vs_signal_gap)
        iv_state = self._iv_state(research, event_driver_pack)
        mispricing_score = self._mispricing_score(
            alignment_state=alignment_state,
            divergence_state=divergence_state,
            iv_state=iv_state,
        )
        watchlist_status = self._watchlist_status(
            thesis_snapshot=thesis_snapshot,
            event_driver_pack=event_driver_pack,
            alignment_state=alignment_state,
            divergence_state=divergence_state,
            iv_state=iv_state,
        )
        watchlist_status = self._apply_decay_and_exit_rules(
            thesis_snapshot=thesis_snapshot,
            alignment_state=alignment_state,
            divergence_state=divergence_state,
            watchlist_status=watchlist_status,
        )
        entry_reference_zone_research = self._entry_reference_zone(
            spot=research.eurusd_spot,
            fair_value_proxy=fair_value_proxy,
            status=watchlist_status,
        )
        watchlist_time_decay = self._time_decay_rule(watchlist_status)
        watchlist_note_auto = (
            f"Alignment={alignment_state.value}; Divergence={divergence_state.value}; "
            f"IV={iv_state.value}; Watchlist={watchlist_status.value}."
        )

        reasons = [
            f"Fair value proxy={fair_value_proxy:.4f}; gap={price_vs_signal_gap:.4f}.",
            f"Mispricing score={mispricing_score:.2f}.",
            watchlist_time_decay,
        ]
        if thesis_snapshot.thesis_state == ThesisState.REPRICING_CONFIRMATION:
            reasons.append("Price is already beginning to confirm the thesis, so mispricing priority is reduced.")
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
            alignment_state=alignment_state,
            divergence_state=divergence_state,
            iv_state=iv_state,
            reasons=tuple(reasons),
        )

    def _alignment_state(
        self,
        event_driver_pack: EventDriverPack,
        thesis_snapshot: ThesisSnapshot,
    ) -> AlignmentState:
        if thesis_snapshot.thesis_status == ThesisStatus.INVALIDATE or thesis_snapshot.thesis_state in {
            ThesisState.THESIS_EXHAUSTED,
            ThesisState.THESIS_INVALIDATED,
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
        alignment_state: AlignmentState,
        divergence_state: DivergenceState,
        iv_state: IVState,
    ) -> float:
        alignment_score = {
            AlignmentState.ALIGNED: 1.0,
            AlignmentState.MIXED: 0.45,
            AlignmentState.NOT_ALIGNED: 0.0,
        }[alignment_state]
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
        return _clamp((0.50 * alignment_score) + (0.35 * divergence_score) + (0.15 * iv_score))

    def _watchlist_status(
        self,
        thesis_snapshot: ThesisSnapshot,
        event_driver_pack: EventDriverPack,
        alignment_state: AlignmentState,
        divergence_state: DivergenceState,
        iv_state: IVState,
    ) -> WatchlistStatus:
        if thesis_snapshot.thesis_status == ThesisStatus.INVALIDATE:
            return WatchlistStatus.OFF
        if thesis_snapshot.thesis_state in {ThesisState.THESIS_EXHAUSTED, ThesisState.THESIS_INVALIDATED}:
            return WatchlistStatus.OFF
        if thesis_snapshot.thesis_expiry_hint < thesis_snapshot.state_transition_log[-1]["recorded_at"]:
            return WatchlistStatus.OFF
        if alignment_state == AlignmentState.NOT_ALIGNED:
            return WatchlistStatus.OFF

        if alignment_state == AlignmentState.ALIGNED:
            if divergence_state == DivergenceState.LARGE and iv_state in {IVState.SUPPORT, IVState.NEUTRAL}:
                return WatchlistStatus.HIGH_PRIORITY
            if divergence_state == DivergenceState.LARGE and iv_state == IVState.NO_SUPPORT:
                return WatchlistStatus.ON
            if divergence_state == DivergenceState.MEDIUM:
                return WatchlistStatus.ON
            if divergence_state == DivergenceState.SMALL and iv_state == IVState.SUPPORT:
                return WatchlistStatus.ON
            return WatchlistStatus.OFF

        if alignment_state == AlignmentState.MIXED:
            if divergence_state == DivergenceState.LARGE and iv_state in {IVState.SUPPORT, IVState.NEUTRAL}:
                return WatchlistStatus.ON
            return WatchlistStatus.OFF

        return WatchlistStatus.OFF

    def _apply_decay_and_exit_rules(
        self,
        thesis_snapshot: ThesisSnapshot,
        alignment_state: AlignmentState,
        divergence_state: DivergenceState,
        watchlist_status: WatchlistStatus,
    ) -> WatchlistStatus:
        if thesis_snapshot.thesis_state in {ThesisState.THESIS_EXHAUSTED, ThesisState.THESIS_INVALIDATED}:
            return WatchlistStatus.OFF
        if thesis_snapshot.thesis_expiry_hint < thesis_snapshot.state_transition_log[-1]["recorded_at"]:
            return WatchlistStatus.OFF
        if alignment_state == AlignmentState.NOT_ALIGNED:
            return WatchlistStatus.OFF
        if thesis_snapshot.thesis_state == ThesisState.REPRICING_CONFIRMATION and watchlist_status == WatchlistStatus.HIGH_PRIORITY:
            return WatchlistStatus.ON
        if divergence_state == DivergenceState.SMALL and watchlist_status == WatchlistStatus.ON:
            return WatchlistStatus.OFF
        return watchlist_status

    def _entry_reference_zone(
        self,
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
                "before decaying to on, or to off if thesis weakens."
            )
        if status == WatchlistStatus.ON:
            return (
                f"on may persist for at most {self.config.watchlist_on_max_days} trading days "
                "before decaying to off if divergence does not expand."
            )
        return "off remains off until a new mispricing window is detected."
