from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from .common import (
    ContractValidationError,
    DataProvenance,
    ErrorState,
    ExecutionObject,
    SignalObject,
    ensure_non_empty_string,
    ensure_positive_number,
    ensure_probability,
    ensure_utc_datetime,
)


def _all_missing(values: tuple[float | None, ...]) -> bool:
    return all(value is None for value in values)


@dataclass(frozen=True)
class SignalSnapshot:
    provenance: DataProvenance
    error_state: ErrorState
    signal_spot_eurusd: float
    signal_object: SignalObject = SignalObject.EURUSD_SPOT
    runtime_mode: str = "replay"
    eur_ois_3m: float | None = None
    eur_ois_1y: float | None = None
    usd_ois_3m: float | None = None
    usd_ois_1y: float | None = None
    eu_2y: float | None = None
    eu_10y: float | None = None
    us_2y: float | None = None
    us_10y: float | None = None
    eurusd_realized_vol: float | None = None
    eurusd_iv: float | None = None
    event_calendar: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        ensure_positive_number("signal_spot_eurusd", self.signal_spot_eurusd)
        if self.signal_object != SignalObject.EURUSD_SPOT:
            raise ContractValidationError("signal_object must be fixed to EURUSD_spot")
        if self.runtime_mode not in {"live", "replay"}:
            raise ContractValidationError("runtime_mode must be either live or replay")
        if _all_missing(
            (
                self.eur_ois_3m,
                self.eur_ois_1y,
                self.usd_ois_3m,
                self.usd_ois_1y,
                self.eu_2y,
                self.eu_10y,
                self.us_2y,
                self.us_10y,
            )
        ):
            raise ContractValidationError(
                "At least one OIS or curve field must be present in SignalSnapshot"
            )
        if self.runtime_mode == "live" and self.eurusd_iv is None:
            raise ContractValidationError("eurusd_iv is required in live mode")


@dataclass(frozen=True)
class ExecutionSnapshot:
    provenance: DataProvenance
    error_state: ErrorState
    exec_symbol_front: str
    execution_object: ExecutionObject = ExecutionObject.EUR_FUTURES_FRONT
    exec_bid: float | None = None
    exec_ask: float | None = None
    exec_last: float | None = None
    front_expiry: date | None = None
    days_to_expiry: int | None = None
    signal_exec_basis: float | None = None
    basis_deviation_flag: bool = False
    realtime_bars: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        ensure_non_empty_string("exec_symbol_front", self.exec_symbol_front)
        if self.execution_object != ExecutionObject.EUR_FUTURES_FRONT:
            raise ContractValidationError(
                "execution_object must be fixed to EUR_futures_front"
            )
        if self.days_to_expiry is not None and self.days_to_expiry < 0:
            raise ContractValidationError("days_to_expiry must be >= 0")
        for field_name, value in (
            ("exec_bid", self.exec_bid),
            ("exec_ask", self.exec_ask),
            ("exec_last", self.exec_last),
        ):
            ensure_positive_number(field_name, value)


@dataclass(frozen=True)
class DriverPack:
    provenance: DataProvenance
    error_state: ErrorState
    driver_snapshot_summary: str
    eur_ois_slope: float | None = None
    usd_ois_slope: float | None = None
    ois_slope_diff: float | None = None
    eu_us_2y_spread: float | None = None
    eu_us_10y_spread: float | None = None
    eu_curve_slope: float | None = None
    us_curve_slope: float | None = None
    curve_confirmation_flag: bool = False
    iv_complacency_flag: bool = False
    front_end_policy_driver: float | None = None
    curve_confirmation_driver: float | None = None
    long_end_relative_growth_driver: float | None = None
    volatility_complacency_driver: float | None = None
    driver_strength_score: float | None = None

    def __post_init__(self) -> None:
        ensure_non_empty_string("driver_snapshot_summary", self.driver_snapshot_summary)
        ensure_probability("driver_strength_score", self.driver_strength_score)


@dataclass(frozen=True)
class RegimeDecision:
    provenance: DataProvenance
    error_state: ErrorState
    regime_state: str
    regime_version_id: str
    regime_start_time: datetime
    regime_refresh_reason: str
    regime_summary_auto: str
    regime_confidence: float | None = None
    regime_half_life_hint: datetime | None = None
    regime_break_conditions: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        ensure_non_empty_string("regime_state", self.regime_state)
        ensure_non_empty_string("regime_version_id", self.regime_version_id)
        ensure_utc_datetime("regime_start_time", self.regime_start_time)
        ensure_non_empty_string("regime_refresh_reason", self.regime_refresh_reason)
        ensure_non_empty_string("regime_summary_auto", self.regime_summary_auto)
        ensure_probability("regime_confidence", self.regime_confidence)
        if self.regime_half_life_hint is not None:
            ensure_utc_datetime("regime_half_life_hint", self.regime_half_life_hint)
        for index, item in enumerate(self.regime_break_conditions):
            if not item or not item.strip():
                raise ContractValidationError(
                    f"regime_break_conditions[{index}] cannot be empty"
                )


@dataclass(frozen=True)
class EpisodeState:
    provenance: DataProvenance
    error_state: ErrorState
    episode_state: str
    episode_status: str
    episode_version_id: str
    episode_expiry_hint: datetime
    state_transition_reason: str
    episode_parent_regime_id: str
    dominant_driver: str | None = None
    dominant_driver_confidence: float | None = None
    next_catalyst: str | None = None
    state_transition_log: list[dict[str, Any]] = field(default_factory=list)
    episode_reseed_eligible: bool = False
    episode_reseed_reason: str | None = None
    override_applied: bool = False

    def __post_init__(self) -> None:
        ensure_non_empty_string("episode_state", self.episode_state)
        ensure_non_empty_string("episode_status", self.episode_status)
        ensure_non_empty_string("episode_version_id", self.episode_version_id)
        ensure_utc_datetime("episode_expiry_hint", self.episode_expiry_hint)
        ensure_non_empty_string("state_transition_reason", self.state_transition_reason)
        ensure_non_empty_string("episode_parent_regime_id", self.episode_parent_regime_id)
        ensure_probability("dominant_driver_confidence", self.dominant_driver_confidence)
        for index, item in enumerate(self.state_transition_log):
            if not item:
                raise ContractValidationError(
                    f"state_transition_log[{index}] cannot be an empty object"
                )


ThesisState = EpisodeState
