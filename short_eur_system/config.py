from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import tomllib


@dataclass(frozen=True)
class WorkflowConfig:
    research_stale_after_minutes: int = 180
    execution_stale_after_seconds: int = 30
    basis_alert_threshold: float = 0.0015
    event_window_hours: float = 72.0
    event_near_hours: float = 24.0
    event_too_close_hours: float = 6.0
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
    stop_sigma_multiplier: float = 1.60
    target_sigma_multiplier: float = 2.80
    risk_budget_usd: float = 2500.0
    contract_multiplier: int = 125000
    starter_entry_half_width: float = 0.0006
    medium_deviation_entry_half_width: float = 0.0004
    overlap_entry_buffer: float = 0.0002

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "WorkflowConfig":
        return cls(**data)


def load_config(path: str | Path) -> WorkflowConfig:
    config_path = Path(path)
    payload = tomllib.loads(config_path.read_text())
    workflow = payload.get("workflow", {})
    return WorkflowConfig.from_mapping(workflow)
