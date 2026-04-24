from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import tomllib


@dataclass(frozen=True)
class WorkflowConfig:
    enable_regime_layer: bool = True
    enable_episode_reseed: bool = True
    enable_contract_continuity_note: bool = True
    research_stale_after_minutes: int = 180
    execution_stale_after_seconds: int = 30
    basis_alert_threshold: float = 0.0015
    event_window_hours: float = 72.0
    event_near_hours: float = 24.0
    event_too_close_hours: float = 6.0
    event_override_min_bias: float = -1.0
    event_override_max_bias: float = 1.0
    event_override_name_max_length: int = 120
    event_override_hours_tolerance: float = 1.0
    manual_fair_value_estimate: float | None = 0.95
    ecb_ois_3m_ric: str = "ESTR3MAVG="
    fed_ois_3m_ric: str = "SOFR3MAVG="
    ecb_ois_1y_ric: str = "ESTR1YAVG="
    # Provisional 1Y USD SOFR mapping until a stricter execution-version source is finalized.
    fed_ois_1y_ric: str = ".SR1Y"
    eurusd_iv_ric: str = "EUR3MO="
    invalidation_event_bias_threshold: float = 0.20
    front_end_bearish_threshold_bp: float = -5.0
    front_end_conviction_threshold_bp: float = -10.0
    curve_confirmation_2y_threshold_bp: float = -140.0
    curve_confirmation_10y_threshold_bp: float = -100.0
    long_end_growth_threshold_bp: float = -150.0
    iv_complacency_threshold_pct: float = 9.0
    iv_support_multiple: float = 1.25
    mispricing_entry_threshold: float = 0.0100
    mispricing_exit_threshold: float = 0.0040
    watchlist_score_threshold: float = 0.60
    deviation_medium_threshold: float = 0.0015
    deviation_large_threshold: float = 0.0035
    max_execution_spread: float = 0.00020
    expiry_near_days: int = 10
    expiry_too_close_days: int = 3
    event_shock_max_days: int = 3
    policy_overshoot_max_days: int = 5
    repricing_start_max_days: int = 5
    mispricing_window_max_days: int = 3
    repricing_confirmation_max_days: int = 5
    watchlist_high_priority_max_days: int = 3
    watchlist_on_max_days: int = 5
    default_ticket_validity_days: int = 3
    default_holding_period_days: int = 10
    regime_favorable_threshold: float = 0.60
    regime_invalid_threshold: float = 0.25
    regime_half_life_days: int = 15
    regime_neutral_gate_cap: bool = True
    regime_fx_sanity_buffer: float = 0.0040
    stop_sigma_multiplier: float = 1.60
    target_sigma_multiplier: float = 2.80
    risk_budget_usd: float = 2500.0
    contract_multiplier: int = 125000
    starter_entry_half_width: float = 0.0006
    medium_deviation_entry_half_width: float = 0.0004
    overlap_entry_buffer: float = 0.0002
    rrfv_model_version: str = "rrfv.mvp.v1"
    rrfv_intercept: float = 1.1000
    rrfv_b1: float = 0.00030
    rrfv_b2: float = 0.00012
    rrfv_b3: float = 0.00005
    rrfv_band_sigma_multiplier: float = 0.80
    rrfv_min_band_half_width: float = 0.00250
    rrfv_fallback_band_half_width: float = 0.00400
    rrfv_medium_zscore_threshold: float = 1.0
    rrfv_large_zscore_threshold: float = 2.0
    rrfv_estimation_window: str = "governed_static_coefficients_2026-03-17"

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "WorkflowConfig":
        return cls(**data)


def load_config(path: str | Path) -> WorkflowConfig:
    config_path = Path(path)
    payload = tomllib.loads(config_path.read_text())
    workflow = payload.get("workflow", {})
    return WorkflowConfig.from_mapping(workflow)
