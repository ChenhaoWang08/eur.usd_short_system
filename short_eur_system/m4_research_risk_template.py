from __future__ import annotations

from datetime import timedelta
from math import sqrt

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    EpisodeSnapshot,
    EpisodeState,
    RegimeDecision,
    RegimeState,
    ResearchRiskTemplate,
    WatchlistItem,
    WatchlistStatus,
)
from .runtime_errors import WorkflowRuntimeError


class ResearchRiskTemplateEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        watchlist_item: WatchlistItem,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
    ) -> ResearchRiskTemplate:
        research = context.research_snapshot
        if research.data_mode == "live" and research.eurusd_implied_vol_pct is None:
            raise WorkflowRuntimeError(
                module_name="M4 Research Risk Template",
                source_tag="LSEG",
                error_code="M0_REQUIRED_SIGNAL_FIELD_MISSING",
                error_message="Live IV is required before M4 can generate a research risk draft.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "fetch_mode": research.data_mode,
                    "reason": "live IV missing at M4 boundary",
                },
            )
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
            regime_decision.regime_state != RegimeState.SHORT_EUR_INVALID
            and entry_zone is not None
            and watchlist_item.watchlist_status != WatchlistStatus.OFF
            and episode_snapshot.episode_state
            not in {EpisodeState.EPISODE_EXHAUSTED, EpisodeState.EPISODE_INVALIDATED, EpisodeState.EPISODE_IDLE}
        )
        validity_end = min(
            episode_snapshot.episode_expiry_hint,
            research.as_of + timedelta(days=self.config.default_ticket_validity_days),
        )

        return ResearchRiskTemplate(
            research_entry_zone=entry_zone,
            research_invalidation_price=research_invalidation_price,
            research_invalidation=(
                f"Invalidate the research setup if EUR/USD spot trades above {research_invalidation_price:.4f}."
            ),
            episode_invalidation=(
                "Invalidate the current episode if front-end repricing and curve confirmation stop supporting "
                "the live short EUR window."
            ),
            regime_invalidation=(
                "Invalidate the higher-level regime if research-layer policy, curve, and macro confirmation "
                "no longer support a persistent short EUR bias."
            ),
            event_invalidation=(
                f"Invalidate if the {research.event_name} path no longer matches the episode interpretation."
            ),
            research_soft_target=research_soft_target,
            ticket_validity_window={
                "start": research.as_of,
                "end": validity_end,
            },
            research_rr_estimate=rr_estimate,
            event_risk_note=(
                f"Next catalyst={research.event_name}; hours_to_event={research.hours_to_event:.1f}; "
                f"regime={regime_decision.regime_state.value}; episode={episode_snapshot.episode_state.value}."
            ),
            draft_confidence=draft_confidence,
            is_valid=is_valid,
            notes=(
                f"watchlist_status={watchlist_item.watchlist_status.value}",
                "Research template remains research-layer only and must be rechecked in M5.",
            ),
        )
