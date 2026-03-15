from __future__ import annotations

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, EventDriverPack


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _negative_score(value: float, activation: float, conviction: float) -> float:
    if value >= activation:
        return 0.0
    if value <= conviction:
        return 1.0
    return _clamp((activation - value) / (activation - conviction))


class EventDriverPackEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(self, context: CanonicalMarketContext) -> EventDriverPack:
        research = context.research_snapshot
        front_end_spread_impulse = (
            (research.ecb_ois_3m_change_bp - research.fed_ois_3m_change_bp)
            + (research.ecb_ois_1y_change_bp - research.fed_ois_1y_change_bp)
        ) / 2
        front_end_alignment = (
            front_end_spread_impulse <= self.config.front_end_bearish_threshold_bp
        )

        curve_confirmation = (
            research.eu_us_2y_spread_bp <= self.config.curve_confirmation_2y_threshold_bp
            and research.eu_us_10y_spread_bp
            <= self.config.curve_confirmation_10y_threshold_bp
        )
        event_window_active = abs(research.hours_to_event) <= self.config.event_window_hours

        front_end_score = _negative_score(
            front_end_spread_impulse,
            self.config.front_end_bearish_threshold_bp,
            self.config.front_end_conviction_threshold_bp,
        )
        curve_score = (
            0.6
            if curve_confirmation
            else 0.3
            if research.eu_us_2y_spread_bp <= self.config.curve_confirmation_2y_threshold_bp
            or research.eu_us_10y_spread_bp
            <= self.config.curve_confirmation_10y_threshold_bp
            else 0.0
        )
        volatility_support = (
            5.0 <= research.eurusd_realized_vol_pct <= 14.0
            and (
                research.eurusd_implied_vol_pct is None
                or research.eurusd_implied_vol_pct >= research.eurusd_realized_vol_pct * 0.85
            )
        )
        volatility_score = 1.0 if volatility_support else 0.35
        event_bias_score = _clamp(-research.event_bias)
        euro_bearish_score = _clamp(
            (0.35 * front_end_score)
            + (0.25 * curve_score)
            + (0.25 * event_bias_score)
            + (0.15 * volatility_score)
        )

        reasons: list[str] = [
            f"Front-end OIS differential impulse = {front_end_spread_impulse:.1f}bp.",
            f"EU-US 2Y spread = {research.eu_us_2y_spread_bp:.1f}bp; 10Y spread = {research.eu_us_10y_spread_bp:.1f}bp.",
            f"Event window active = {event_window_active}.",
        ]
        if front_end_alignment:
            reasons.append("Front-end repricing is EUR-bearish.")
        if curve_confirmation:
            reasons.append("2Y and 10Y spreads confirm the short EUR thesis.")
        if volatility_support:
            reasons.append("Volatility regime supports a thematic move rather than a noisy squeeze.")
        if context.research_stale:
            reasons.append("Research snapshot is stale; conviction should be treated with caution.")

        return EventDriverPack(
            event_name=research.event_name,
            event_window_active=event_window_active,
            front_end_spread_impulse_bp=front_end_spread_impulse,
            front_end_alignment=front_end_alignment,
            curve_confirmation=curve_confirmation,
            front_end_score=front_end_score,
            curve_score=curve_score,
            volatility_score=volatility_score,
            event_bias_score=event_bias_score,
            euro_bearish_score=euro_bearish_score,
            reasons=tuple(reasons),
        )
