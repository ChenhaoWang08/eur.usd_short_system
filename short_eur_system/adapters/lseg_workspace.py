from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
import statistics
from typing import Any

try:
    import lseg.data as ld
except ImportError:  # pragma: no cover - exercised by runtime environments without the SDK.
    ld = None

import pandas as pd

from ..domain import EventOverride, LSEGResearchSnapshot
from ..runtime_errors import WorkflowRuntimeError


def _to_optional_float(value: Any) -> float | None:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(numeric):
        return None
    return numeric


def _mid_from_row(row: pd.Series, bid_field: str = "BID", ask_field: str = "ASK") -> float | None:
    bid = _to_optional_float(row.get(bid_field))
    ask = _to_optional_float(row.get(ask_field))
    if bid is not None and ask is not None:
        return (bid + ask) / 2
    return bid if bid is not None else ask


def _yield_from_row(row: pd.Series) -> float | None:
    bid_yield = _to_optional_float(row.get("SEC_YLD_1"))
    ask_yield = _to_optional_float(row.get("SEC_YLD_2"))
    if bid_yield is not None and ask_yield is not None:
        return (bid_yield + ask_yield) / 2
    return bid_yield if bid_yield is not None else ask_yield


def _latest_price_series(history: pd.DataFrame) -> list[float]:
    for field in ("MID_PRICE", "TRDPRC_1", "VALUE", "FIXING_1", "BID", "ASK"):
        if field not in history.columns:
            continue
        values = [_to_optional_float(item) for item in history[field].tolist()]
        filtered = [float(item) for item in values if item is not None]
        if filtered:
            return filtered
    return []


@dataclass(frozen=True)
class LsegWorkspaceConfig:
    app_key: str
    manual_fair_value_estimate: float = 0.95
    eurusd_ric: str = "EUR="
    us_2y_ric: str = "US2YT=RR"
    us_10y_ric: str = "US10YT=RR"
    eu_2y_ric: str = "DE2YT=RR"
    eu_10y_ric: str = "DE10YT=RR"
    eur_ois_3m_ric: str | None = "ESTR3MAVG="
    eur_ois_1y_ric: str | None = "ESTR1YAVG="
    usd_ois_3m_ric: str | None = "SOFR3MAVG="
    # .SR1Y is a provisional 1Y USD SOFR mapping.
    usd_ois_1y_ric: str | None = ".SR1Y"
    eurusd_iv_ric: str | None = "EUR3MO="
    history_count: int = 22
    ois_history_count: int = 2


class LsegWorkspaceAdapter:
    def __init__(self, config: LsegWorkspaceConfig) -> None:
        self.config = config

    def fetch_research_snapshot(
        self,
        event_override: EventOverride | None = None,
    ) -> LSEGResearchSnapshot:
        if ld is None:
            raise ImportError(
                "lseg.data is not installed. Install the LSEG SDK to use live research fetching."
            )

        fetch_started_at = datetime.now(timezone.utc)

        ld.open_session(app_key=self.config.app_key)
        try:
            snapshot = self._fetch_snapshot_table()
            spot_history = ld.get_history(
                self.config.eurusd_ric,
                interval="1D",
                count=self.config.history_count,
            )
            ois_changes = self._fetch_ois_changes()
            eurusd_iv = self._fetch_required_eurusd_iv()
        finally:
            ld.close_session()

        missing_fields: list[str] = []
        override_log: list[dict[str, Any]] = []
        notes: list[str] = []

        spot_row = snapshot.loc[self.config.eurusd_ric]
        eurusd_spot = _mid_from_row(spot_row)
        if eurusd_spot is None:
            raise ValueError(f"LSEG did not return a usable spot quote for {self.config.eurusd_ric}.")

        eu_2y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.eu_2y_ric]),
            label="EU 2Y yield",
        )
        us_2y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.us_2y_ric]),
            label="US 2Y yield",
        )
        eu_10y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.eu_10y_ric]),
            label="EU 10Y yield",
        )
        us_10y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.us_10y_ric]),
            label="US 10Y yield",
        )

        fair_value_estimate = float(self.config.manual_fair_value_estimate)
        notes.append(
            f"fair_value_estimate sourced from manual research input = {fair_value_estimate:.4f}."
        )

        event_fields = {
            "event_name": "Live market snapshot",
            "hours_to_event": 999.0,
            "event_bias": 0.0,
        }
        if event_override is None:
            missing_fields.extend(["event_name", "hours_to_event", "event_bias"])
            notes.append(
                "Event metadata is using neutral live defaults because no event-calendar bridge is wired and no Event Override was provided."
            )
        else:
            if event_override.expires_at <= fetch_started_at:
                raise ValueError("Event Override expired before the live research snapshot was fetched.")
            event_fields = {
                "event_name": event_override.event_name,
                "hours_to_event": event_override.hours_to_event,
                "event_bias": event_override.event_bias,
            }
            notes.append(
                f"Event metadata was bridged via Event Override reason_code={event_override.reason_code.value}."
            )
            override_log.extend(
                self._build_event_override_log(
                    event_override=event_override,
                    original_event_fields={
                        "event_name": "Live market snapshot",
                        "hours_to_event": 999.0,
                        "event_bias": 0.0,
                    },
                    applied_at=fetch_started_at,
                )
            )

        realized_vol = self._compute_realized_vol(spot_history)
        requested_fields = [
            "eurusd_spot",
            "eu_2y_yield_bp",
            "us_2y_yield_bp",
            "eu_10y_yield_bp",
            "us_10y_yield_bp",
            "ecb_ois_3m_change_bp",
            "fed_ois_3m_change_bp",
            "ecb_ois_1y_change_bp",
            "fed_ois_1y_change_bp",
            "eurusd_realized_vol_pct",
            "eurusd_implied_vol_pct",
            "event_name",
            "hours_to_event",
            "event_bias",
            "fair_value_estimate",
        ]
        returned_fields = [
            "eurusd_spot",
            "fair_value_estimate",
            "eu_2y_yield_bp",
            "us_2y_yield_bp",
            "eu_10y_yield_bp",
            "us_10y_yield_bp",
            "ecb_ois_3m_change_bp",
            "fed_ois_3m_change_bp",
            "ecb_ois_1y_change_bp",
            "fed_ois_1y_change_bp",
            "eurusd_realized_vol_pct",
        ]
        returned_fields.append("eurusd_implied_vol_pct")
        if event_override is not None:
            returned_fields.extend(["event_name", "hours_to_event", "event_bias"])

        fetch_log = {
            "adapter_name": "LsegWorkspaceAdapter",
            "source_tag": "LSEG",
            "requested_fields": requested_fields,
            "returned_fields": returned_fields,
            "missing_fields": sorted(set(missing_fields)),
            "as_of": fetch_started_at.isoformat(),
            "latency_seconds": max(
                0.0,
                (datetime.now(timezone.utc) - fetch_started_at).total_seconds(),
            ),
            "mode": "live",
            "event_override_applied": event_override is not None,
            "configured_eurusd_iv_ric": self.config.eurusd_iv_ric,
            "manual_inputs": {
                "fair_value_estimate": fair_value_estimate,
            },
        }
        notes.append("Live EUR/USD spot, rates, and OIS snapshots were fetched from LSEG Workspace.")

        return LSEGResearchSnapshot(
            as_of=fetch_started_at,
            eurusd_spot=eurusd_spot,
            fair_value_estimate=fair_value_estimate,
            ecb_ois_3m_change_bp=ois_changes["ecb_ois_3m_change_bp"],
            fed_ois_3m_change_bp=ois_changes["fed_ois_3m_change_bp"],
            ecb_ois_1y_change_bp=ois_changes["ecb_ois_1y_change_bp"],
            fed_ois_1y_change_bp=ois_changes["fed_ois_1y_change_bp"],
            eu_2y_yield_bp=eu_2y_yield_bp,
            us_2y_yield_bp=us_2y_yield_bp,
            eu_10y_yield_bp=eu_10y_yield_bp,
            us_10y_yield_bp=us_10y_yield_bp,
            eurusd_realized_vol_pct=realized_vol,
            eurusd_implied_vol_pct=eurusd_iv,
            event_name=str(event_fields["event_name"]),
            hours_to_event=float(event_fields["hours_to_event"]),
            event_bias=float(event_fields["event_bias"]),
            notes=tuple(notes),
            source_tag="LSEG",
            data_mode="live",
            fetch_log=fetch_log,
            event_override=event_override,
            override_log=tuple(override_log),
        )

    def _fetch_snapshot_table(self) -> pd.DataFrame:
        fields = ["BID", "ASK", "SEC_YLD_1", "SEC_YLD_2"]
        universe = [
            self.config.eurusd_ric,
            self.config.us_2y_ric,
            self.config.us_10y_ric,
            self.config.eu_2y_ric,
            self.config.eu_10y_ric,
        ]
        snapshot = ld.get_data(universe, fields)
        if "Instrument" not in snapshot.columns:
            raise ValueError("LSEG snapshot response is missing the Instrument column.")
        return snapshot.set_index("Instrument")

    def _fetch_ois_changes(self) -> dict[str, float]:
        mapping = {
            "ecb_ois_3m_change_bp": self.config.eur_ois_3m_ric,
            "fed_ois_3m_change_bp": self.config.usd_ois_3m_ric,
            "ecb_ois_1y_change_bp": self.config.eur_ois_1y_ric,
            "fed_ois_1y_change_bp": self.config.usd_ois_1y_ric,
        }
        missing_fields = [field_name for field_name, ric in mapping.items() if not ric]
        if missing_fields:
            raise WorkflowRuntimeError(
                module_name="LsegWorkspaceAdapter",
                source_tag="LSEG",
                error_code="LSEG_OIS_RIC_MISSING",
                error_message="Live OIS fetch is blocking because one or more required LSEG OIS RICs are not configured.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": missing_fields[0],
                    "missing_fields": missing_fields,
                    "configured_ric": mapping,
                    "fetch_mode": "live",
                    "reason": "required OIS RIC configuration is missing",
                },
            )

        resolved: dict[str, float] = {}
        for field_name, ric in mapping.items():
            history = self._fetch_ois_history(field_name=field_name, ric=ric)
            resolved[field_name] = self._compute_change_bp(history, label=field_name, ric=ric)
        return resolved

    def _fetch_required_eurusd_iv(self) -> float:
        if not self.config.eurusd_iv_ric:
            raise WorkflowRuntimeError(
                module_name="LsegWorkspaceAdapter",
                source_tag="LSEG",
                error_code="LSEG_IV_RIC_MISSING",
                error_message="Live IV fetch is blocking because EUR/USD implied vol RIC is not configured.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "configured_ric": self.config.eurusd_iv_ric,
                    "fetch_mode": "live",
                    "reason": "required EUR/USD implied vol RIC is missing",
                },
            )
        try:
            history = ld.get_history(self.config.eurusd_iv_ric, interval="1D", count=1)
        except Exception as exc:  # pragma: no cover - defensive wrapper around SDK/network failures.
            raise WorkflowRuntimeError(
                module_name="LsegWorkspaceAdapter",
                source_tag="LSEG",
                error_code="LSEG_IV_FETCH_FAILED",
                error_message="Live IV fetch failed for EUR/USD implied vol.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "configured_ric": self.config.eurusd_iv_ric,
                    "fetch_mode": "live",
                    "reason": str(exc),
                },
            ) from exc

        values = _latest_price_series(history)
        if not values:
            raise WorkflowRuntimeError(
                module_name="LsegWorkspaceAdapter",
                source_tag="LSEG",
                error_code="LSEG_IV_REQUIRED_MISSING",
                error_message="Live IV source returned no usable EUR/USD implied vol values.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": "eurusd_implied_vol_pct",
                    "configured_ric": self.config.eurusd_iv_ric,
                    "fetch_mode": "live",
                    "reason": "no usable EUR/USD implied vol values returned",
                },
            )
        return values[-1]

    def _fetch_ois_history(self, *, field_name: str, ric: str) -> pd.DataFrame:
        try:
            return ld.get_history(ric, interval="1D", count=self.config.ois_history_count)
        except Exception as exc:  # pragma: no cover - defensive wrapper around SDK/network failures.
            raise WorkflowRuntimeError(
                module_name="LsegWorkspaceAdapter",
                source_tag="LSEG",
                error_code="LSEG_OIS_FETCH_FAILED",
                error_message=f"Live OIS fetch failed for {field_name}.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": field_name,
                    "configured_ric": ric,
                    "fetch_mode": "live",
                    "reason": str(exc),
                },
            ) from exc

    def _compute_change_bp(self, history: pd.DataFrame, *, label: str, ric: str) -> float:
        values = _latest_price_series(history)
        if len(values) < 2:
            raise WorkflowRuntimeError(
                module_name="LsegWorkspaceAdapter",
                source_tag="LSEG",
                error_code="LSEG_OIS_SOURCE_UNAVAILABLE",
                error_message=f"Live OIS source did not return enough history to compute {label}.",
                blocking=True,
                degraded_mode=False,
                payload={
                    "field_name": label,
                    "configured_ric": ric,
                    "fetch_mode": "live",
                    "reason": "not enough history points to compute bp change",
                },
            )
        return (values[-1] - values[-2]) * 100.0

    def _compute_realized_vol(self, history: pd.DataFrame) -> float:
        prices = _latest_price_series(history)
        if len(prices) < 3:
            raise ValueError("Not enough LSEG history points to compute realized volatility.")

        log_returns = [
            math.log(current / previous)
            for previous, current in zip(prices, prices[1:])
            if previous > 0 and current > 0
        ]
        if len(log_returns) < 2:
            raise ValueError("Not enough positive price observations to compute realized volatility.")

        return statistics.stdev(log_returns) * math.sqrt(252) * 100

    def _resolve_yield(
        self,
        live_value: float | None,
        label: str,
    ) -> float:
        if live_value is not None:
            return live_value
        raise ValueError(f"{label} is unavailable from LSEG.")

    def _build_event_override_log(
        self,
        *,
        event_override: EventOverride,
        original_event_fields: dict[str, Any],
        applied_at: datetime,
    ) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        updated_event_fields = {
            "event_name": event_override.event_name,
            "hours_to_event": event_override.hours_to_event,
            "event_bias": event_override.event_bias,
        }
        for field_name, new_value in updated_event_fields.items():
            entries.append(
                {
                    "module_name": "M0 Data Adapter Layer",
                    "override_field": field_name,
                    "original_value": original_event_fields[field_name],
                    "new_value": new_value,
                    "reason_code": event_override.reason_code.value,
                    "source_type": event_override.source_type,
                    "entered_by": event_override.entered_by,
                    "entered_at": event_override.entered_at.isoformat(),
                    "expires_at": event_override.expires_at.isoformat(),
                    "timestamp": applied_at.isoformat(),
                }
            )
        return entries
