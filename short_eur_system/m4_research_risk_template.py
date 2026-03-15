from __future__ import annotations

from datetime import timedelta
from math import sqrt

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    ResearchRiskTemplate,
    ThesisSnapshot,
    ThesisState,
    WatchlistItem,
    WatchlistStatus,
)


class ResearchRiskTemplateEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        watchlist_item: WatchlistItem,
        thesis_snapshot: ThesisSnapshot,
    ) -> ResearchRiskTemplate:
        research = context.research_snapshot
        entry_zone = watchlist_item.entry_reference_zone_research
        implied_vol = research.eurusd_implied_vol_pct
        realized_vol = research.eurusd_realized_vol_pct
        daily_sigma = research.eurusd_spot * (realized_vol / 100.0) / sqrt(252)
        research_invalidation_price = research.eurusd_spot + (
            daily_sigma * self.config.stop_sigma_multiplier
        )
        research_soft_target = min(
            research.fair_value_estimate,
            research.eurusd_spot - (daily_sigma * self.config.target_sigma_multiplier),
        )
        risk_bps = max(
            0.0,
            ((research_invalidation_price - research.eurusd_spot) / research.eurusd_spot) * 10000,
        )
        reward_bps = max(
            0.0,
            ((research.eurusd_spot - research_soft_target) / research.eurusd_spot) * 10000,
        )
        rr_estimate = reward_bps / risk_bps if risk_bps > 0 else None
        draft_confidence = (
            "low"
            if implied_vol is None or watchlist_item.watchlist_status == WatchlistStatus.ON
            else "high"
            if watchlist_item.watchlist_status == WatchlistStatus.HIGH_PRIORITY
            else "medium"
        )
        is_valid = (
            entry_zone is not None
            and watchlist_item.watchlist_status != WatchlistStatus.OFF
            and thesis_snapshot.thesis_state
            not in {ThesisState.THESIS_EXHAUSTED, ThesisState.THESIS_INVALIDATED}
        )
        validity_end = min(
            thesis_snapshot.thesis_expiry_hint,
            research.as_of + timedelta(days=self.config.default_ticket_validity_days),
        )

        return ResearchRiskTemplate(
            research_entry_zone=entry_zone,
            research_invalidation_price=research_invalidation_price,
            research_invalidation=(
                f"Invalidate the research setup if EUR/USD spot trades above {research_invalidation_price:.4f}."
            ),
            thesis_invalidation=(
                "Front-end repricing and curve confirmation no longer support the short EUR thesis."
            ),
            event_invalidation=(
                f"Invalidate if the {research.event_name} path no longer matches the thesis interpretation."
            ),
            research_soft_target=research_soft_target,
            ticket_validity_window={
                "start": research.as_of,
                "end": validity_end,
            },
            research_rr_estimate=rr_estimate,
            event_risk_note=(
                f"Next catalyst={research.event_name}; hours_to_event={research.hours_to_event:.1f}."
            ),
            draft_confidence=draft_confidence,
            is_valid=is_valid,
            notes=(
                f"watchlist_status={watchlist_item.watchlist_status.value}",
                "Research template remains research-layer only and must be rechecked in M5.",
            ),
        )
