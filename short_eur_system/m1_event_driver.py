from __future__ import annotations

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, EventDriverPack, M1EvidenceSurface
from .runtime_errors import WorkflowRuntimeError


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
        if research.data_mode == "live" and research.eurusd_implied_vol_pct is None:
            raise WorkflowRuntimeError(
                module_name="M1 Driver Pack",
                source_tag="LSEG",
                error_code="M0_REQUIRED_SIGNAL_FIELD_MISSING",
                error_message="Live IV is required before M1 can generate driver pack outputs.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "fetch_mode": research.data_mode,
                    "reason": "live IV missing at M1 boundary",
                },
            )

        eur_ois_slope = research.ecb_ois_1y_change_bp - research.ecb_ois_3m_change_bp
        usd_ois_slope = research.fed_ois_1y_change_bp - research.fed_ois_3m_change_bp
        ois_slope_diff = eur_ois_slope - usd_ois_slope
        eu_us_2y_spread = research.eu_us_2y_spread_bp
        eu_us_10y_spread = research.eu_us_10y_spread_bp
        eu_curve_slope = research.eu_curve_slope_bp
        us_curve_slope = research.us_curve_slope_bp

        front_end_policy_driver = _negative_score(
            research.front_end_policy_impulse_bp,
            self.config.front_end_bearish_threshold_bp,
            self.config.front_end_conviction_threshold_bp,
        )
        curve_confirmation_flag = (
            eu_us_10y_spread <= self.config.curve_confirmation_10y_threshold_bp
            and (
                eu_us_2y_spread <= self.config.curve_confirmation_2y_threshold_bp
                or eu_curve_slope <= us_curve_slope
            )
        )
        curve_confirmation_driver = (
            1.0
            if curve_confirmation_flag
            else 0.55
            if eu_us_10y_spread <= self.config.curve_confirmation_10y_threshold_bp
            else 0.0
        )
        long_end_relative_growth_driver = _negative_score(
            eu_us_10y_spread,
            self.config.curve_confirmation_10y_threshold_bp,
            self.config.long_end_growth_threshold_bp,
        )
        iv_complacency_flag = False
        if research.eurusd_implied_vol_pct is not None:
            iv_ceiling = max(
                self.config.iv_complacency_threshold_pct,
                research.eurusd_realized_vol_pct * self.config.iv_support_multiple,
            )
            iv_complacency_flag = research.eurusd_implied_vol_pct <= iv_ceiling
        volatility_complacency_driver = (
            1.0
            if iv_complacency_flag
            else 0.5
            if research.eurusd_implied_vol_pct is None and research.data_mode != "live"
            else 0.0
        )
        driver_strength_score = _clamp(
            (0.40 * front_end_policy_driver)
            + (0.25 * curve_confirmation_driver)
            + (0.25 * long_end_relative_growth_driver)
            + (0.10 * volatility_complacency_driver)
        )

        support_signals: list[str] = []
        weakness_signals: list[str] = []
        uncertainty_flags: list[str] = []

        if front_end_policy_driver >= 0.60:
            support_signals.append("front_end_policy_driver")
        elif front_end_policy_driver < 0.35:
            weakness_signals.append("front_end_policy_driver_weak")

        if curve_confirmation_flag:
            support_signals.append("curve_confirmation_flag")
        else:
            weakness_signals.append("curve_confirmation_absent")

        if long_end_relative_growth_driver >= 0.50:
            support_signals.append("long_end_relative_growth_driver")
        elif long_end_relative_growth_driver < 0.35:
            weakness_signals.append("long_end_relative_growth_driver_weak")

        if iv_complacency_flag:
            support_signals.append("iv_complacency_flag")
        elif research.eurusd_implied_vol_pct is None and research.data_mode != "live":
            uncertainty_flags.append("iv_missing_replay_neutralized")
        else:
            weakness_signals.append("iv_not_supportive")

        if context.research_stale:
            uncertainty_flags.append("research_stale")

        evidence_contract = M1EvidenceSurface(
            contract_version="m1.v1",
            layer_role="driver_evidence_layer",
            conclusion_ownership="regime_episode_workflow_not_owned",
            evidence_inputs={
                "front_end_policy_impulse_bp": research.front_end_policy_impulse_bp,
                "eu_us_2y_spread_bp": eu_us_2y_spread,
                "eu_us_10y_spread_bp": eu_us_10y_spread,
                "eu_curve_slope_bp": eu_curve_slope,
                "us_curve_slope_bp": us_curve_slope,
                "eurusd_realized_vol_pct": research.eurusd_realized_vol_pct,
                "eurusd_implied_vol_pct": research.eurusd_implied_vol_pct,
            },
            normalized_evidence={
                "front_end_policy_driver": front_end_policy_driver,
                "curve_confirmation_driver": curve_confirmation_driver,
                "long_end_relative_growth_driver": long_end_relative_growth_driver,
                "volatility_complacency_driver": volatility_complacency_driver,
                "curve_confirmation_flag": curve_confirmation_flag,
                "iv_complacency_flag": iv_complacency_flag,
            },
            aggregate_evidence_strength=driver_strength_score,
            support_signals=tuple(support_signals),
            weakness_signals=tuple(weakness_signals),
            uncertainty_flags=tuple(uncertainty_flags),
            legacy_semantic_leakage_fields=(
                "driver_strength_score",
                "front_end_alignment",
                "curve_confirmation",
                "euro_bearish_score",
            ),
        )

        summary_parts = [
            f"OIS slope diff={ois_slope_diff:.1f}bp",
            f"10Y spread={eu_us_10y_spread:.1f}bp",
            f"curve_confirmation={curve_confirmation_flag}",
            f"iv_complacency={iv_complacency_flag}",
            f"evidence_strength={driver_strength_score:.2f}",
        ]
        if context.research_stale:
            summary_parts.append("research_stale=true")

        reasons = [
            f"Front-end policy impulse={research.front_end_policy_impulse_bp:.1f}bp.",
            f"EU/US 2Y spread={eu_us_2y_spread:.1f}bp; 10Y spread={eu_us_10y_spread:.1f}bp.",
            f"EU curve slope={eu_curve_slope:.1f}bp; US curve slope={us_curve_slope:.1f}bp.",
        ]
        if curve_confirmation_flag:
            reasons.append("Front-end repricing and curve structure support the short EUR evidence set.")
        if iv_complacency_flag:
            reasons.append("Implied volatility remains calm versus realized volatility, which adds supportive evidence.")
        if context.research_stale:
            reasons.append("Research snapshot is stale; treat driver evidence as degraded.")

        return EventDriverPack(
            eur_ois_slope=eur_ois_slope,
            usd_ois_slope=usd_ois_slope,
            ois_slope_diff=ois_slope_diff,
            eu_us_2y_spread=eu_us_2y_spread,
            eu_us_10y_spread=eu_us_10y_spread,
            eu_curve_slope=eu_curve_slope,
            us_curve_slope=us_curve_slope,
            curve_confirmation_flag=curve_confirmation_flag,
            iv_complacency_flag=iv_complacency_flag,
            front_end_policy_driver=front_end_policy_driver,
            curve_confirmation_driver=curve_confirmation_driver,
            long_end_relative_growth_driver=long_end_relative_growth_driver,
            volatility_complacency_driver=volatility_complacency_driver,
            driver_snapshot_summary="; ".join(summary_parts) + ".",
            driver_strength_score=driver_strength_score,
            reasons=tuple(reasons),
            evidence_contract=evidence_contract,
        )
