from __future__ import annotations

from math import sqrt

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, ResearchRiskTemplate, WatchlistItem


class ResearchRiskTemplateEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        watchlist_item: WatchlistItem,
    ) -> ResearchRiskTemplate:
        research = context.research_snapshot
        daily_sigma = (
            research.eurusd_spot * (research.eurusd_realized_vol_pct / 100) / sqrt(252)
        )
        entry_reference_spot = research.eurusd_spot
        stop_reference_spot = entry_reference_spot + (
            daily_sigma * self.config.stop_sigma_multiplier
        )
        statistical_target = entry_reference_spot - (
            daily_sigma * self.config.target_sigma_multiplier
        )
        target_reference_spot = min(research.fair_value_estimate, statistical_target)

        max_loss_bps = ((stop_reference_spot - entry_reference_spot) / entry_reference_spot) * 10000
        reward_bps = ((entry_reference_spot - target_reference_spot) / entry_reference_spot) * 10000
        risk_reward_ratio = reward_bps / max_loss_bps if max_loss_bps > 0 else 0.0
        holding_horizon_days = max(
            1,
            min(
                self.config.default_holding_period_days,
                context.execution_snapshot.days_to_expiry - self.config.min_days_to_expiry,
            ),
        )

        invalidation_triggers = (
            "ECB/Fed front-end repricing differential stops favoring USD over EUR.",
            "EUR/USD spot breaks above the research stop reference.",
            "Signal/execution basis exceeds the configured alert threshold.",
        )
        notes = (
            f"Watchlist status = {watchlist_item.status.value}.",
            "Risk template is expressed in spot terms and will be mapped to futures in M6.",
        )

        return ResearchRiskTemplate(
            entry_reference_spot=entry_reference_spot,
            stop_reference_spot=stop_reference_spot,
            target_reference_spot=target_reference_spot,
            risk_reward_ratio=risk_reward_ratio,
            holding_horizon_days=holding_horizon_days,
            max_loss_bps=max_loss_bps,
            invalidation_triggers=invalidation_triggers,
            notes=notes,
        )
