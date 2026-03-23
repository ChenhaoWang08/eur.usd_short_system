from __future__ import annotations

import math

from .config import WorkflowConfig
from .domain import CanonicalMarketContext, RatesRelativeFairValueOutput


def _is_finite_number(value: float | None) -> bool:
    return value is not None and math.isfinite(value)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class RatesRelativeFairValueEngine:
    def __init__(self, config: WorkflowConfig) -> None:
        self.config = config

    def run(self, context: CanonicalMarketContext) -> RatesRelativeFairValueOutput:
        research = context.research_market_snapshot
        freshness_status = "stale" if context.research_stale else "fresh"
        raw_inputs = {
            "eurusd_spot": research.eurusd_spot,
            "ecb_ois_3m_change_bp": research.ecb_ois_3m_change_bp,
            "ecb_ois_1y_change_bp": research.ecb_ois_1y_change_bp,
            "fed_ois_3m_change_bp": research.fed_ois_3m_change_bp,
            "fed_ois_1y_change_bp": research.fed_ois_1y_change_bp,
            "eu_2y_yield_bp": research.eu_2y_yield_bp,
            "us_2y_yield_bp": research.us_2y_yield_bp,
            "eu_10y_yield_bp": research.eu_10y_yield_bp,
            "us_10y_yield_bp": research.us_10y_yield_bp,
        }
        missing_inputs = tuple(
            field_name for field_name, value in raw_inputs.items() if not _is_finite_number(value)
        )
        if missing_inputs:
            return self._fallback_output(
                context=context,
                missing_inputs=missing_inputs,
                freshness_status=freshness_status,
            )

        x1 = (
            (research.ecb_ois_1y_change_bp - research.ecb_ois_3m_change_bp)
            - (research.fed_ois_1y_change_bp - research.fed_ois_3m_change_bp)
        )
        x2 = research.eu_2y_yield_bp - research.us_2y_yield_bp
        x3 = research.eu_10y_yield_bp - research.us_10y_yield_bp

        fair_value_estimate = (
            self.config.rrfv_intercept
            + (self.config.rrfv_b1 * x1)
            + (self.config.rrfv_b2 * x2)
            + (self.config.rrfv_b3 * x3)
        )
        band_half_width = self._band_half_width(context, fallback_applied=False)
        mispricing_gap = research.eurusd_spot - fair_value_estimate
        mispricing_zscore = self._zscore(mispricing_gap, band_half_width)
        mispricing_state = self._mispricing_state(mispricing_gap, mispricing_zscore)
        model_confidence = self._model_confidence(context, fallback_applied=False)
        return RatesRelativeFairValueOutput(
            contract_version="valuation.v1",
            fair_value_estimate=fair_value_estimate,
            fair_value_band_low=fair_value_estimate - band_half_width,
            fair_value_band_high=fair_value_estimate + band_half_width,
            mispricing_gap=mispricing_gap,
            mispricing_zscore=mispricing_zscore,
            mispricing_state=mispricing_state,
            model_confidence=model_confidence,
            model_version=self.config.rrfv_model_version,
            feature_snapshot={
                "x1_ois_curve_diff_bp": x1,
                "x2_2y_spread_bp": x2,
                "x3_10y_spread_bp": x3,
            },
            coefficient_snapshot={
                "intercept": self.config.rrfv_intercept,
                "b1_x1_ois_curve_diff": self.config.rrfv_b1,
                "b2_x2_2y_spread": self.config.rrfv_b2,
                "b3_x3_10y_spread": self.config.rrfv_b3,
            },
            estimation_window=self.config.rrfv_estimation_window,
            fallback_applied=False,
            fallback_reason=None,
            availability_status="derived",
            source_reference="rates_relative_fair_value_engine",
            freshness_status=freshness_status,
            provenance={
                "research_source_tag": research.source_tag,
                "research_data_mode": research.data_mode,
                "research_as_of": research.as_of,
                "input_mapping": tuple(raw_inputs.keys()),
            },
        )

    def _fallback_output(
        self,
        *,
        context: CanonicalMarketContext,
        missing_inputs: tuple[str, ...],
        freshness_status: str,
    ) -> RatesRelativeFairValueOutput:
        research = context.research_market_snapshot
        valuation_context = context.valuation_context
        band_half_width = self._band_half_width(context, fallback_applied=True)
        if valuation_context is not None and valuation_context.fair_value_estimate is not None:
            fair_value_estimate = valuation_context.fair_value_estimate
            mispricing_gap = research.eurusd_spot - fair_value_estimate
            mispricing_zscore = self._zscore(mispricing_gap, band_half_width)
            return RatesRelativeFairValueOutput(
                contract_version="valuation.v1",
                fair_value_estimate=fair_value_estimate,
                fair_value_band_low=fair_value_estimate - band_half_width,
                fair_value_band_high=fair_value_estimate + band_half_width,
                mispricing_gap=mispricing_gap,
                mispricing_zscore=mispricing_zscore,
                mispricing_state=self._mispricing_state(mispricing_gap, mispricing_zscore),
                model_confidence=self._model_confidence(context, fallback_applied=True),
                model_version=self.config.rrfv_model_version,
                feature_snapshot={
                    "x1_ois_curve_diff_bp": None,
                    "x2_2y_spread_bp": None,
                    "x3_10y_spread_bp": None,
                },
                coefficient_snapshot={
                    "intercept": self.config.rrfv_intercept,
                    "b1_x1_ois_curve_diff": self.config.rrfv_b1,
                    "b2_x2_2y_spread": self.config.rrfv_b2,
                    "b3_x3_10y_spread": self.config.rrfv_b3,
                },
                estimation_window=self.config.rrfv_estimation_window,
                fallback_applied=True,
                fallback_reason="required_inputs_missing:" + ",".join(missing_inputs),
                availability_status="fallback",
                source_reference=valuation_context.source_reference,
                freshness_status=freshness_status,
                provenance={
                    "research_source_tag": research.source_tag,
                    "research_data_mode": research.data_mode,
                    "research_as_of": research.as_of,
                    "missing_inputs": missing_inputs,
                    "fallback_source_type": valuation_context.source_type,
                },
            )
        return RatesRelativeFairValueOutput(
            contract_version="valuation.v1",
            fair_value_estimate=None,
            fair_value_band_low=None,
            fair_value_band_high=None,
            mispricing_gap=None,
            mispricing_zscore=None,
            mispricing_state="unavailable",
            model_confidence=0.0,
            model_version=self.config.rrfv_model_version,
            feature_snapshot={
                "x1_ois_curve_diff_bp": None,
                "x2_2y_spread_bp": None,
                "x3_10y_spread_bp": None,
            },
            coefficient_snapshot={
                "intercept": self.config.rrfv_intercept,
                "b1_x1_ois_curve_diff": self.config.rrfv_b1,
                "b2_x2_2y_spread": self.config.rrfv_b2,
                "b3_x3_10y_spread": self.config.rrfv_b3,
            },
            estimation_window=self.config.rrfv_estimation_window,
            fallback_applied=True,
            fallback_reason="required_inputs_missing:" + ",".join(missing_inputs),
            availability_status="unavailable",
            source_reference="valuation_output.unavailable",
            freshness_status=freshness_status,
            provenance={
                "research_source_tag": research.source_tag,
                "research_data_mode": research.data_mode,
                "research_as_of": research.as_of,
                "missing_inputs": missing_inputs,
                "fallback_source_type": None if valuation_context is None else valuation_context.source_type,
            },
        )

    def _band_half_width(
        self,
        context: CanonicalMarketContext,
        *,
        fallback_applied: bool,
    ) -> float:
        research = context.research_market_snapshot
        realized_vol = research.eurusd_realized_vol_pct
        implied_vol = research.eurusd_implied_vol_pct
        if _is_finite_number(realized_vol):
            daily_sigma = research.eurusd_spot * (realized_vol / 100.0) / math.sqrt(252)
            return max(
                daily_sigma * self.config.rrfv_band_sigma_multiplier,
                self.config.rrfv_min_band_half_width,
            )
        if _is_finite_number(implied_vol):
            daily_sigma = research.eurusd_spot * (implied_vol / 100.0) / math.sqrt(252)
            return max(
                daily_sigma * self.config.rrfv_band_sigma_multiplier,
                self.config.rrfv_min_band_half_width,
            )
        if fallback_applied:
            return self.config.rrfv_fallback_band_half_width
        return self.config.rrfv_min_band_half_width

    @staticmethod
    def _zscore(mispricing_gap: float, band_half_width: float) -> float:
        if not _is_finite_number(band_half_width) or band_half_width <= 0:
            return 0.0
        return mispricing_gap / band_half_width

    def _mispricing_state(self, mispricing_gap: float, mispricing_zscore: float) -> str:
        if mispricing_zscore >= self.config.rrfv_large_zscore_threshold:
            return "rich_large"
        if mispricing_zscore >= self.config.rrfv_medium_zscore_threshold:
            return "rich_medium"
        if mispricing_zscore <= -self.config.rrfv_large_zscore_threshold:
            return "cheap_large"
        if mispricing_zscore <= -self.config.rrfv_medium_zscore_threshold:
            return "cheap_medium"
        if mispricing_gap > 0:
            return "rich_small"
        if mispricing_gap < 0:
            return "cheap_small"
        return "near_fair"

    def _model_confidence(
        self,
        context: CanonicalMarketContext,
        *,
        fallback_applied: bool,
    ) -> float:
        research = context.research_market_snapshot
        confidence = 0.70
        if _is_finite_number(research.eurusd_realized_vol_pct):
            confidence += 0.10
        if _is_finite_number(research.eurusd_implied_vol_pct):
            confidence += 0.10
        if context.research_stale:
            confidence -= 0.10
        if fallback_applied:
            confidence -= 0.45
        return _clamp(confidence)
