from __future__ import annotations

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    GateColor,
    GatekeepingDecision,
    SuggestedTier,
    ThesisSnapshot,
    WatchlistItem,
    WatchlistStatus,
)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class FinalGatekeepingEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        thesis_snapshot: ThesisSnapshot,
        watchlist_item: WatchlistItem,
    ) -> GatekeepingDecision:
        execution = context.execution_snapshot
        technical_alignment = execution.last <= execution.session_vwap
        price_action_alignment = (
            execution.bar_close <= execution.bar_open and execution.last <= execution.bar_close
        )
        spread_ok = execution.spread <= self.config.max_execution_spread
        expiry_ok = execution.days_to_expiry >= self.config.min_days_to_expiry
        basis_ok = not context.basis_deviation_flag

        gate_score = _clamp(
            (0.35 * watchlist_item.mispricing_score)
            + (0.25 * thesis_snapshot.conviction_score)
            + (0.15 * (1.0 if technical_alignment else 0.25))
            + (0.15 * (1.0 if price_action_alignment else 0.20))
            + (0.10 * (1.0 if spread_ok and expiry_ok else 0.20))
            - (0.25 if not basis_ok else 0.0)
            - (0.10 if context.execution_stale else 0.0)
        )

        timing_ready = (
            watchlist_item.status == WatchlistStatus.ARMED
            and technical_alignment
            and price_action_alignment
            and spread_ok
            and expiry_ok
            and basis_ok
            and not context.execution_stale
        )

        if not expiry_ok or context.execution_stale:
            color = GateColor.RED
        elif timing_ready and gate_score >= self.config.green_gate_min_score:
            color = GateColor.GREEN
        elif (
            watchlist_item.status in {WatchlistStatus.ACTIVE, WatchlistStatus.ARMED}
            and gate_score >= self.config.amber_gate_min_score
        ):
            color = GateColor.AMBER
        else:
            color = GateColor.RED

        if color == GateColor.GREEN and gate_score >= 0.90:
            suggested_tier = SuggestedTier.TIER_1
        elif color == GateColor.GREEN:
            suggested_tier = SuggestedTier.TIER_2
        elif color == GateColor.AMBER:
            suggested_tier = SuggestedTier.TIER_3
        else:
            suggested_tier = SuggestedTier.NO_TRADE

        reasons: list[str] = [
            f"Gate score = {gate_score:.2f}.",
            f"Execution spread = {execution.spread:.5f}.",
            f"Basis deviation flag = {context.basis_deviation_flag}.",
        ]
        if technical_alignment:
            reasons.append("Realtime price is trading below session VWAP.")
        if price_action_alignment:
            reasons.append("Latest bar is consistent with short-side price action.")
        if not spread_ok:
            reasons.append("Execution spread is too wide for clean entry.")
        if not expiry_ok:
            reasons.append("Front contract is too close to expiry.")
        if context.execution_stale:
            reasons.append("Realtime execution snapshot is stale.")

        return GatekeepingDecision(
            color=color,
            suggested_tier=suggested_tier,
            gate_score=gate_score,
            timing_ready=timing_ready,
            technical_alignment=technical_alignment,
            price_action_alignment=price_action_alignment,
            basis_deviation_flag=context.basis_deviation_flag,
            reasons=tuple(reasons),
        )
