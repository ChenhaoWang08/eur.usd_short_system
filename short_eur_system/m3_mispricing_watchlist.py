from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    EventDriverPack,
    ThesisSnapshot,
    ThesisState,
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
        spot_fair_value_gap = research.eurusd_spot - research.fair_value_estimate
        spot_fair_value_gap_bps = (spot_fair_value_gap / research.eurusd_spot) * 10000
        gap_score = _clamp(spot_fair_value_gap / self.config.watchlist_gap_threshold)
        mispricing_score = _clamp(
            (0.50 * gap_score)
            + (0.20 * event_driver_pack.front_end_score)
            + (0.20 * event_driver_pack.curve_score)
            + (0.10 * event_driver_pack.volatility_score)
        )

        watch_zone_low = research.fair_value_estimate + (self.config.watchlist_gap_threshold / 2)
        watch_zone_high = research.eurusd_spot

        status = WatchlistStatus.PASSIVE
        if (
            thesis_snapshot.state in {ThesisState.ACTIVE_SHORT, ThesisState.CONVICTION_SHORT}
            and mispricing_score >= self.config.watchlist_score_threshold
            and spot_fair_value_gap > 0
        ):
            status = WatchlistStatus.ARMED
        elif thesis_snapshot.state in {
            ThesisState.MONITORING,
            ThesisState.ACTIVE_SHORT,
            ThesisState.CONVICTION_SHORT,
        } and spot_fair_value_gap > 0:
            status = WatchlistStatus.ACTIVE

        if context.basis_deviation_flag and status == WatchlistStatus.ARMED:
            status = WatchlistStatus.ACTIVE

        reasons: list[str] = [
            f"Spot-fair value gap = {spot_fair_value_gap:.4f} ({spot_fair_value_gap_bps:.1f}bp).",
            f"Mispricing score = {mispricing_score:.2f}.",
        ]
        if status == WatchlistStatus.ARMED:
            reasons.append("Setup is armed for final gatekeeping.")
        elif status == WatchlistStatus.ACTIVE:
            reasons.append("Setup is on the watchlist but not fully armed.")
        else:
            reasons.append("Setup is informational only.")
        if context.basis_deviation_flag:
            reasons.append("Basis deviation prevents the watchlist from being marked as execution-ready.")

        return WatchlistItem(
            status=status,
            mispricing_score=mispricing_score,
            spot_fair_value_gap=spot_fair_value_gap,
            spot_fair_value_gap_bps=spot_fair_value_gap_bps,
            watch_zone_low=watch_zone_low,
            watch_zone_high=watch_zone_high,
            reasons=tuple(reasons),
        )
