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
    RatesRelativeFairValueOutput,
    RegimeDecision,
    RegimeState,
    SetupQualificationContract,
    TacticalFairValueProxy,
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
        valuation_output: RatesRelativeFairValueOutput,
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
        tactical_fair_value_proxy = self._build_tactical_fair_value_proxy(context, valuation_output)
        fair_value_proxy = (
            research.eurusd_spot
            if tactical_fair_value_proxy.proxy_value is None
            else tactical_fair_value_proxy.proxy_value
        )
        price_vs_signal_gap = research.eurusd_spot - fair_value_proxy

        regime_alignment_state = self._regime_alignment_state(regime_decision)
        episode_alignment_state = self._episode_alignment_state(event_driver_pack, episode_snapshot)
        divergence_state = self._divergence_state(price_vs_signal_gap)
        proxy_available = tactical_fair_value_proxy.proxy_value is not None
        iv_state = self._iv_state(research, event_driver_pack)
        mispricing_score = (
            0.0
            if not proxy_available
            else self._mispricing_score(
                regime_alignment_state=regime_alignment_state,
                episode_alignment_state=episode_alignment_state,
                divergence_state=divergence_state,
                iv_state=iv_state,
            )
        )
        watchlist_status = self._watchlist_status(
            regime_decision=regime_decision,
            episode_snapshot=episode_snapshot,
            regime_alignment_state=regime_alignment_state,
            episode_alignment_state=episode_alignment_state,
            divergence_state=divergence_state,
            iv_state=iv_state,
            proxy_available=proxy_available,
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
            f"ValuationMode={tactical_fair_value_proxy.valuation_mode}; "
            f"ValuationAvailability={tactical_fair_value_proxy.availability_status}; "
            f"FallbackTriggered={str(tactical_fair_value_proxy.fallback_triggered).lower()}; "
            f"MispricingState={valuation_output.mispricing_state}; "
            f"MispricingZScore={valuation_output.mispricing_zscore if valuation_output.mispricing_zscore is not None else 'unavailable'}; "
            f"RegimeAlignment={regime_alignment_state.value}; "
            f"EpisodeAlignment={episode_alignment_state.value}; "
            f"Divergence={divergence_state.value}; IV={iv_state.value}; "
            f"Watchlist={watchlist_status.value}."
        )
        setup_contract = self._build_setup_contract(
            context=context,
            regime_decision=regime_decision,
            episode_snapshot=episode_snapshot,
            watchlist_status=watchlist_status,
            regime_alignment_state=regime_alignment_state,
            episode_alignment_state=episode_alignment_state,
            divergence_state=divergence_state,
            tactical_fair_value_proxy=tactical_fair_value_proxy,
            valuation_output=valuation_output,
            entry_reference_zone_research=entry_reference_zone_research,
            iv_state=iv_state,
        )
        watchlist_note_auto += (
            f" SetupState={setup_contract.setup_state}; "
            f"SetupTier={setup_contract.setup_tier}; "
            f"ValuationAlignment={setup_contract.regime_valuation_alignment_state}."
        )

        reasons = [
            (
                f"Tactical fair value proxy mode={tactical_fair_value_proxy.valuation_mode}; "
                f"availability={tactical_fair_value_proxy.availability_status}; "
                f"source={tactical_fair_value_proxy.source_reference}."
            ),
            f"Fair value proxy={fair_value_proxy:.4f}; gap={price_vs_signal_gap:.4f}.",
            (
                f"mispricing_state={valuation_output.mispricing_state}; "
                f"mispricing_zscore={valuation_output.mispricing_zscore if valuation_output.mispricing_zscore is not None else 'unavailable'}; "
                f"model_version={valuation_output.model_version}."
            ),
            f"Mispricing score={mispricing_score:.2f}.",
            watchlist_time_decay,
            (
                f"setup_state={setup_contract.setup_state}; "
                f"setup_tier={setup_contract.setup_tier}; "
                f"mispricing_significance={setup_contract.mispricing_significance}; "
                f"valuation_alignment={setup_contract.regime_valuation_alignment_state}."
            ),
        ]
        if tactical_fair_value_proxy.fallback_triggered:
            reasons.append("Legacy manual fair_value_estimate fallback was used to populate the tactical proxy.")
        if tactical_fair_value_proxy.proxy_value is None:
            reasons.append("Tactical fair value proxy unavailable; watchlist was forced off and mispricing score set to 0.00.")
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
            tactical_fair_value_proxy=tactical_fair_value_proxy,
            setup_contract=setup_contract,
            window_generation_reason=window_generation_reason,
            window_decay_reason=window_decay_reason,
            window_reseed_flag=window_reseed_flag,
            reasons=tuple(reasons),
        )

    def _build_setup_contract(
        self,
        *,
        context: CanonicalMarketContext,
        regime_decision: RegimeDecision,
        episode_snapshot: EpisodeSnapshot,
        watchlist_status: WatchlistStatus,
        regime_alignment_state: AlignmentState,
        episode_alignment_state: AlignmentState,
        divergence_state: DivergenceState,
        tactical_fair_value_proxy: TacticalFairValueProxy,
        valuation_output: RatesRelativeFairValueOutput,
        entry_reference_zone_research: dict[str, float] | None,
        iv_state: IVState,
    ) -> SetupQualificationContract:
        mispricing_significance = self._mispricing_significance(valuation_output.mispricing_zscore)
        (
            regime_valuation_alignment_state,
            alignment_reason,
            alignment_blocker,
            alignment_downgrade,
        ) = self._regime_valuation_alignment(regime_decision, valuation_output)

        qualification_blockers: list[str] = []
        qualification_downgrades: list[str] = []

        if tactical_fair_value_proxy.proxy_value is None:
            qualification_blockers.append("valuation_unavailable")
        if alignment_blocker is not None:
            qualification_blockers.append(alignment_blocker)
        if episode_snapshot.episode_state in {
            EpisodeState.EPISODE_IDLE,
            EpisodeState.EPISODE_INVALIDATED,
            EpisodeState.EPISODE_EXHAUSTED,
        }:
            qualification_blockers.append("episode_not_progressible")
        elif episode_alignment_state == AlignmentState.NOT_ALIGNED:
            qualification_blockers.append("episode_not_aligned")

        if alignment_downgrade is not None:
            qualification_downgrades.append(alignment_downgrade)
        if episode_alignment_state == AlignmentState.MIXED:
            qualification_downgrades.append("episode_alignment_mixed")
        if iv_state == IVState.NO_SUPPORT:
            qualification_downgrades.append("iv_not_supportive")
        if tactical_fair_value_proxy.fallback_triggered:
            qualification_downgrades.append("valuation_fallback")
        if context.basis_deviation_flag:
            qualification_downgrades.append("basis_deviation_flag")
        if divergence_state == DivergenceState.SMALL:
            qualification_downgrades.append("mispricing_not_significant")

        blockers = tuple(dict.fromkeys(qualification_blockers))
        downgrades = tuple(dict.fromkeys(qualification_downgrades))

        setup_state = self._setup_state(
            watchlist_status=watchlist_status,
            blockers=blockers,
            entry_reference_zone_research=entry_reference_zone_research,
            episode_snapshot=episode_snapshot,
            regime_valuation_alignment_state=regime_valuation_alignment_state,
        )
        setup_tier = self._setup_tier(
            setup_state=setup_state,
            watchlist_status=watchlist_status,
            mispricing_significance=mispricing_significance,
        )
        entry_readiness_state = self._entry_readiness_state(
            setup_state=setup_state,
            entry_reference_zone_research=entry_reference_zone_research,
        )

        return SetupQualificationContract(
            contract_version="m3_setup.v1",
            setup_state=setup_state,
            watchlist_state=watchlist_status.value,
            setup_tier=setup_tier,
            qualification_reason=(
                f"watchlist={watchlist_status.value}; "
                f"alignment={regime_valuation_alignment_state}; "
                f"entry_readiness={entry_readiness_state}"
            ),
            qualification_blockers=blockers,
            qualification_downgrades=downgrades,
            mispricing_significance=mispricing_significance,
            valuation_alignment=regime_valuation_alignment_state,
            entry_readiness_state=entry_readiness_state,
            setup_regime_state=regime_decision.regime_state.value,
            setup_regime_confidence=regime_decision.regime_confidence,
            regime_valuation_alignment_state=regime_valuation_alignment_state,
            alignment_reason=alignment_reason,
            alignment_blocker=alignment_blocker,
            alignment_downgrade=alignment_downgrade,
            legacy_fields_retained=(
                "watchlist_status",
                "mispricing_score",
                "entry_reference_zone_research",
                "reasons",
            ),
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
        proxy_available: bool,
    ) -> WatchlistStatus:
        if not proxy_available:
            return WatchlistStatus.OFF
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

    def _build_tactical_fair_value_proxy(
        self,
        context: CanonicalMarketContext,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> TacticalFairValueProxy:
        research = context.research_snapshot
        freshness_status = "stale" if context.research_stale else "fresh"
        provenance = {
            "research_source_tag": research.source_tag,
            "research_data_mode": research.data_mode,
            "research_as_of": research.as_of,
            "research_fetch_log_present": research.fetch_log is not None,
            "valuation_output_contract_version": valuation_output.contract_version,
            "valuation_output_model_version": valuation_output.model_version,
            "valuation_output_state": valuation_output.mispricing_state,
            "m0_contract_version": None if context.m0_contract is None else context.m0_contract.contract_version,
        }

        if valuation_output.fair_value_estimate is None:
            return TacticalFairValueProxy(
                contract_version="m3.v1",
                proxy_value=None,
                valuation_mode="unavailable",
                availability_status="unavailable",
                freshness_status=freshness_status,
                fallback_triggered=valuation_output.fallback_applied,
                source_reference=valuation_output.source_reference,
                derivation_note="No tactical fair value proxy could be derived from the valuation mainline.",
                provenance={**provenance, **valuation_output.provenance},
            )

        if valuation_output.fallback_applied:
            return TacticalFairValueProxy(
                contract_version="m3.v1",
                proxy_value=float(valuation_output.fair_value_estimate),
                valuation_mode="legacy_manual_fallback",
                availability_status="fallback",
                freshness_status=freshness_status,
                fallback_triggered=True,
                source_reference=valuation_output.source_reference,
                derivation_note=(
                    "M3 tactical fair value proxy fell back to the compatibility valuation path because the Stage 2 mainline could not derive a clean estimate."
                ),
                provenance={
                    **provenance,
                    **valuation_output.provenance,
                },
            )

        return TacticalFairValueProxy(
            contract_version="m3.v1",
            proxy_value=float(valuation_output.fair_value_estimate),
            valuation_mode="rates_relative_mainline",
            availability_status="derived",
            freshness_status=freshness_status,
            fallback_triggered=False,
            source_reference="valuation_output.fair_value_estimate",
            derivation_note=(
                "M3 tactical fair value proxy uses the Stage 2 rates-relative fair value output on the canonical path."
            ),
            provenance={**provenance, **valuation_output.provenance},
        )

    @staticmethod
    def _mispricing_significance(mispricing_zscore: float | None) -> str:
        if mispricing_zscore is None:
            return "unavailable"
        absolute = abs(mispricing_zscore)
        if absolute >= 2.0:
            return "high"
        if absolute >= 1.0:
            return "medium"
        if absolute > 0:
            return "low"
        return "none"

    def _regime_valuation_alignment(
        self,
        regime_decision: RegimeDecision,
        valuation_output: RatesRelativeFairValueOutput,
    ) -> tuple[str, str, str | None, str | None]:
        if valuation_output.fair_value_estimate is None or valuation_output.mispricing_state == "unavailable":
            return (
                "unavailable",
                "Valuation output is unavailable, so setup alignment cannot be established.",
                "valuation_unavailable",
                None,
            )
        if regime_decision.regime_state == RegimeState.SHORT_EUR_INVALID:
            return (
                "blocked",
                "Regime is invalid, so valuation cannot progress into a short EUR setup.",
                "regime_invalid",
                None,
            )
        if valuation_output.mispricing_state.startswith("rich"):
            if regime_decision.regime_state == RegimeState.SHORT_EUR_FAVORABLE:
                return (
                    "aligned",
                    "EUR is rich versus fair value while regime remains short-EUR favorable.",
                    None,
                    None,
                )
            return (
                "degraded",
                "EUR is rich versus fair value, but regime is neutral so setup is capped rather than blocked.",
                None,
                "neutral_regime_caps_setup",
            )
        if valuation_output.mispricing_state.startswith("cheap"):
            return (
                "conflicted",
                "Valuation implies EUR is cheap, which conflicts with the short-EUR regime direction.",
                "valuation_regime_conflict",
                None,
            )
        return (
            "degraded",
            "Valuation is near fair, so the setup remains observational rather than directional.",
            None,
            "mispricing_not_significant",
        )

    def _setup_state(
        self,
        *,
        watchlist_status: WatchlistStatus,
        blockers: tuple[str, ...],
        entry_reference_zone_research: dict[str, float] | None,
        episode_snapshot: EpisodeSnapshot,
        regime_valuation_alignment_state: str,
    ) -> str:
        if blockers:
            return "blocked"
        if watchlist_status == WatchlistStatus.OFF:
            return "observation"
        if watchlist_status == WatchlistStatus.ON:
            return "watchlist"
        if (
            watchlist_status == WatchlistStatus.HIGH_PRIORITY
            and entry_reference_zone_research is not None
            and episode_snapshot.ticketable_state
            and regime_valuation_alignment_state == "aligned"
        ):
            return "draftable"
        if watchlist_status == WatchlistStatus.HIGH_PRIORITY:
            return "qualified"
        return "observation"

    @staticmethod
    def _setup_tier(
        *,
        setup_state: str,
        watchlist_status: WatchlistStatus,
        mispricing_significance: str,
    ) -> str:
        if setup_state in {"blocked", "observation"}:
            return "none"
        if setup_state == "draftable":
            return "half" if mispricing_significance == "high" else "starter"
        if watchlist_status == WatchlistStatus.HIGH_PRIORITY:
            return "starter"
        return "starter"

    @staticmethod
    def _entry_readiness_state(
        *,
        setup_state: str,
        entry_reference_zone_research: dict[str, float] | None,
    ) -> str:
        if entry_reference_zone_research is None:
            return "zone_missing"
        if setup_state == "draftable":
            return "draftable_ready"
        if setup_state == "qualified":
            return "zone_ready"
        if setup_state == "watchlist":
            return "watchlist_only"
        return "not_ready"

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
