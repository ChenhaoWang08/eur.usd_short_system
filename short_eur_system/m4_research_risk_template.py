from __future__ import annotations

from datetime import timedelta
from math import sqrt

from .config import WorkflowConfig
from .domain import (
    CanonicalMarketContext,
    EpisodeSnapshot,
    EpisodeState,
    ExecutionReferenceZone,
    RatesRelativeFairValueOutput,
    RegimeDecision,
    RegimeState,
    RiskTemplateContract,
    ResearchRiskTemplate,
    WatchlistItem,
    WatchlistStatus,
)
from .runtime_errors import WorkflowRuntimeError
from .serialization import to_serializable


class ResearchRiskTemplateEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(
        self,
        context: CanonicalMarketContext,
        watchlist_item: WatchlistItem,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> ResearchRiskTemplate:
        research = context.research_snapshot
        execution_reference_zone = self._build_execution_reference_zone(
            context=context,
            watchlist_item=watchlist_item,
            blocked=research.data_mode == "live" and research.eurusd_implied_vol_pct is None,
        )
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
                    "execution_reference_zone": to_serializable(execution_reference_zone),
                },
            )
        entry_zone = execution_reference_zone.zone_bounds
        implied_vol = research.eurusd_implied_vol_pct
        realized_vol = research.eurusd_realized_vol_pct
        daily_sigma = research.eurusd_spot * (realized_vol / 100.0) / sqrt(252)
        valuation_reference = self._valuation_reference(
            context=context,
            watchlist_item=watchlist_item,
            valuation_output=valuation_output,
            daily_sigma=daily_sigma,
        )
        research_invalidation_price = research.eurusd_spot + (
            daily_sigma * self.config.stop_sigma_multiplier
        )
        research_soft_target = min(
            valuation_reference,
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
            and execution_reference_zone.availability_status == "derived"
            and entry_zone is not None
            and watchlist_item.watchlist_status != WatchlistStatus.OFF
            and episode_snapshot.episode_state
            not in {EpisodeState.EPISODE_EXHAUSTED, EpisodeState.EPISODE_INVALIDATED, EpisodeState.EPISODE_IDLE}
        )
        validity_end = min(
            episode_snapshot.episode_expiry_hint,
            research.as_of + timedelta(days=self.config.default_ticket_validity_days),
        )
        risk_template_contract = self._build_risk_template_contract(
            context=context,
            watchlist_item=watchlist_item,
            regime_decision=regime_decision,
            valuation_output=valuation_output,
            execution_reference_zone=execution_reference_zone,
            research_invalidation_price=research_invalidation_price,
            research_soft_target=research_soft_target,
            ticket_validity_window={
                "start": research.as_of,
                "end": validity_end,
            },
            research_rr_estimate=rr_estimate,
            is_valid=is_valid,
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
            research_soft_target=research_soft_target,
            ticket_validity_window={
                "start": research.as_of,
                "end": validity_end,
            },
            research_rr_estimate=rr_estimate,
            template_context_note=(
                f"regime={regime_decision.regime_state.value}; episode={episode_snapshot.episode_state.value}; "
                f"zone_mode={execution_reference_zone.derivation_mode}; zone_availability={execution_reference_zone.availability_status}; "
                f"valuation_state={valuation_output.mispricing_state}; valuation_fallback={str(valuation_output.fallback_applied).lower()}."
            ),
            draft_confidence=draft_confidence,
            is_valid=is_valid,
            execution_reference_zone=execution_reference_zone,
            risk_template_contract=risk_template_contract,
            notes=(
                f"watchlist_status={watchlist_item.watchlist_status.value}",
                (
                    f"execution_reference_zone={execution_reference_zone.availability_status}; "
                    f"legacy_mapping_applied={str(execution_reference_zone.legacy_mapping_applied).lower()}"
                ),
                (
                    f"template_quality_state={risk_template_contract.template_quality_state}; "
                    f"template_missing_fields={','.join(risk_template_contract.template_missing_fields) if risk_template_contract.template_missing_fields else 'none'}"
                ),
                "Research template remains research-layer only and must be rechecked in M5.",
            ),
        )

    def _build_execution_reference_zone(
        self,
        *,
        context: CanonicalMarketContext,
        watchlist_item: WatchlistItem,
        blocked: bool,
    ) -> ExecutionReferenceZone:
        research = context.research_snapshot
        tactical_proxy = watchlist_item.tactical_fair_value_proxy
        freshness_status = "stale" if context.research_stale else "fresh"
        provenance = {
            "research_source_tag": research.source_tag,
            "research_data_mode": research.data_mode,
            "research_as_of": research.as_of,
            "watchlist_status": watchlist_item.watchlist_status.value,
            "m3_tactical_proxy_contract_version": (
                None if tactical_proxy is None else tactical_proxy.contract_version
            ),
            "m3_tactical_proxy_mode": None if tactical_proxy is None else tactical_proxy.valuation_mode,
            "m3_tactical_proxy_value": None if tactical_proxy is None else tactical_proxy.proxy_value,
        }
        if blocked:
            return ExecutionReferenceZone(
                contract_version="m4.v1",
                zone_bounds=None,
                availability_status="blocked",
                freshness_status=freshness_status,
                derivation_mode="blocked_live_iv_missing",
                legacy_mapping_applied=False,
                source_reference="blocked_before_zone_derivation",
                derivation_note="Live IV missing blocked M4 before an execution reference zone could be derived.",
                provenance=provenance,
            )

        if watchlist_item.entry_reference_zone_research is None:
            return ExecutionReferenceZone(
                contract_version="m4.v1",
                zone_bounds=None,
                availability_status="missing",
                freshness_status=freshness_status,
                derivation_mode="missing_watchlist_zone",
                legacy_mapping_applied=False,
                source_reference="watchlist_item.entry_reference_zone_research",
                derivation_note=(
                    "M4 did not receive a research entry zone from M3, so execution reference remains explicit missingness."
                ),
                provenance=provenance,
            )

        return ExecutionReferenceZone(
            contract_version="m4.v1",
            zone_bounds=watchlist_item.entry_reference_zone_research,
            availability_status="derived",
            freshness_status=freshness_status,
            derivation_mode="legacy_watchlist_zone_mapped",
            legacy_mapping_applied=True,
            source_reference="watchlist_item.entry_reference_zone_research",
            derivation_note=(
                "M4 canonicalized the legacy M3 research-side entry zone into the execution reference zone surface."
            ),
            provenance=provenance,
        )

    def _valuation_reference(
        self,
        *,
        context: CanonicalMarketContext,
        watchlist_item: WatchlistItem,
        daily_sigma: float,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> float:
        if (
            valuation_output.availability_status == "derived"
            and valuation_output.fair_value_estimate is not None
        ):
            return valuation_output.fair_value_estimate
        tactical_proxy = watchlist_item.tactical_fair_value_proxy
        if (
            tactical_proxy is not None
            and tactical_proxy.proxy_value is not None
            and not tactical_proxy.fallback_triggered
        ):
            return tactical_proxy.proxy_value
        return context.research_snapshot.eurusd_spot - (daily_sigma * self.config.target_sigma_multiplier)

    def _build_risk_template_contract(
        self,
        *,
        context: CanonicalMarketContext,
        watchlist_item: WatchlistItem,
        regime_decision: RegimeDecision,
        valuation_output: RatesRelativeFairValueOutput,
        execution_reference_zone: ExecutionReferenceZone,
        research_invalidation_price: float | None,
        research_soft_target: float | None,
        ticket_validity_window: dict[str, timedelta] | dict[str, object] | None,
        research_rr_estimate: float | None,
        is_valid: bool,
    ) -> RiskTemplateContract:
        setup_contract = watchlist_item.setup_contract
        missing_fields: list[str] = []
        if execution_reference_zone.zone_bounds is None:
            if (
                valuation_output.availability_status != "derived"
                or valuation_output.fair_value_estimate is None
            ):
                missing_fields.append("valuation_output_missing")
            elif setup_contract is not None and setup_contract.setup_state in {"observation", "blocked", "watchlist"}:
                missing_fields.append("setup_not_ready")
            else:
                missing_fields.append("execution_reference_zone_missing")
        if research_invalidation_price is None:
            missing_fields.append("research_invalidation_price_missing")
        if research_soft_target is None:
            missing_fields.append("target_reference_missing")
        if research_rr_estimate is None:
            missing_fields.append("risk_reward_unavailable")
        if ticket_validity_window is None:
            missing_fields.append("validity_window_missing")

        expected_reversion_path = self._expected_reversion_path(valuation_output)
        template_quality_state = self._template_quality_state(
            execution_reference_zone=execution_reference_zone,
            missing_fields=tuple(missing_fields),
            is_valid=is_valid,
        )
        return RiskTemplateContract(
            contract_version="m4_risk.v1",
            entry_reference_zone=execution_reference_zone.zone_bounds,
            invalidation_rule={
                "price_invalidation": research_invalidation_price,
                "episode_invalidation": "episode_support_breaks",
                "regime_invalidation": regime_decision.regime_state.value,
            },
            target_reference=research_soft_target,
            expected_reversion_path=expected_reversion_path,
            validity_window=ticket_validity_window,
            risk_reward_estimate=research_rr_estimate,
            template_quality_state=template_quality_state,
            template_missing_fields=tuple(missing_fields),
            legacy_fields_retained=(
                "research_entry_zone",
                "research_invalidation_price",
                "research_invalidation",
                "research_soft_target",
                "ticket_validity_window",
                "research_rr_estimate",
            ),
            provenance={
                "watchlist_status": watchlist_item.watchlist_status.value,
                "setup_state": None if setup_contract is None else setup_contract.setup_state,
                "valuation_state": valuation_output.mispricing_state,
                "valuation_fallback": valuation_output.fallback_applied,
                "execution_reference_zone_status": execution_reference_zone.availability_status,
            },
        )

    @staticmethod
    def _expected_reversion_path(valuation_output: RatesRelativeFairValueOutput) -> str:
        if valuation_output.mispricing_state.startswith("rich"):
            return "spot_to_fair_value_lower"
        if valuation_output.mispricing_state.startswith("cheap"):
            return "spot_to_fair_value_higher"
        if valuation_output.mispricing_state == "unavailable":
            return "valuation_unavailable"
        return "spot_near_fair_value"

    @staticmethod
    def _template_quality_state(
        *,
        execution_reference_zone: ExecutionReferenceZone,
        missing_fields: tuple[str, ...],
        is_valid: bool,
    ) -> str:
        if execution_reference_zone.availability_status == "blocked":
            return "blocked"
        if is_valid and not missing_fields:
            return "complete"
        if missing_fields:
            return "missing_dependency" if execution_reference_zone.zone_bounds is None else "partial"
        return "partial"
