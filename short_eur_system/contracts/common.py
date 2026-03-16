from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum


class ContractValidationError(ValueError):
    pass


class SourceTag(StrEnum):
    LSEG = "LSEG"
    IBKR = "IBKR"
    DERIVED = "DERIVED"
    MANUAL_OVERRIDE = "MANUAL_OVERRIDE"


class FreshnessFlag(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    MISSING = "missing"
    DERIVED = "derived"


class SignalObject(StrEnum):
    EURUSD_SPOT = "EURUSD_spot"


class ExecutionObject(StrEnum):
    EUR_FUTURES_FRONT = "EUR_futures_front"


KNOWN_SYSTEM_ERROR_CODES = {
    "STALE_SIGNAL_DATA",
    "MISSING_SIGNAL_DATA",
    "MISSING_REALTIME_DATA",
    "BASIS_UNAVAILABLE",
    "THESIS_EXPIRED",
    "INVALID_STATE_TRANSITION",
    "MISPRICING_UNAVAILABLE",
    "REGIME_INVALID",
    "EVENT_TOO_CLOSE",
    "CONTRACT_TOO_CLOSE_TO_EXPIRY",
    "RISK_BUDGET_UNAVAILABLE",
    "GATE_RED_BLOCK",
    "TICKET_INVALID",
}


def ensure_utc_datetime(name: str, value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ContractValidationError(f"{name} must be timezone-aware UTC datetime")
    if value.utcoffset() != timezone.utc.utcoffset(None):
        raise ContractValidationError(f"{name} must be normalized to UTC")


def ensure_non_empty_string(name: str, value: str | None) -> None:
    if value is None or not value.strip():
        raise ContractValidationError(f"{name} must be a non-empty string")


def ensure_probability(name: str, value: float | None) -> None:
    if value is None:
        return
    if not 0.0 <= value <= 1.0:
        raise ContractValidationError(f"{name} must be between 0.0 and 1.0")


def ensure_positive_number(name: str, value: float | None) -> None:
    if value is None:
        return
    if value <= 0:
        raise ContractValidationError(f"{name} must be greater than 0")


@dataclass(frozen=True)
class DataProvenance:
    source_tag: SourceTag
    timestamp: datetime
    freshness_flag: FreshnessFlag

    def __post_init__(self) -> None:
        ensure_utc_datetime("timestamp", self.timestamp)


@dataclass(frozen=True)
class ErrorState:
    error_code: str | None = None
    error_message: str | None = None
    degraded_mode: bool = False
    blocking: bool = False

    def __post_init__(self) -> None:
        if self.error_code is not None:
            ensure_non_empty_string("error_code", self.error_code)
        if self.error_message is not None:
            ensure_non_empty_string("error_message", self.error_message)
