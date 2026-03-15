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
    invalidation_event_bias_threshold: float = 0.20
    front_end_bearish_threshold_bp: float = -5.0
    front_end_conviction_threshold_bp: float = -10.0
    curve_confirmation_2y_threshold_bp: float = -140.0
    curve_confirmation_10y_threshold_bp: float = -100.0
    watchlist_gap_threshold: float = 0.0030
    watchlist_score_threshold: float = 0.60
    thesis_active_score_threshold: float = 0.55
    thesis_conviction_score_threshold: float = 0.72
    green_gate_min_score: float = 0.78
    amber_gate_min_score: float = 0.58
    max_execution_spread: float = 0.00020
    min_days_to_expiry: int = 5
    default_holding_period_days: int = 10
    stop_sigma_multiplier: float = 1.60
    target_sigma_multiplier: float = 2.80
    risk_budget_usd: float = 2500.0
    contract_multiplier: int = 125000

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "WorkflowConfig":
        return cls(**data)


def load_config(path: str | Path) -> WorkflowConfig:
    config_path = Path(path)
    payload = tomllib.loads(config_path.read_text())
    workflow = payload.get("workflow", {})
    return WorkflowConfig.from_mapping(workflow)
