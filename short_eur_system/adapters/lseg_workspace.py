from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
import statistics
from typing import Any

import lseg.data as ld
import pandas as pd

from ..domain import LSEGResearchSnapshot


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


@dataclass(frozen=True)
class LsegWorkspaceConfig:
    app_key: str
    eurusd_ric: str = "EUR="
    us_2y_ric: str = "US2YT=RR"
    us_10y_ric: str = "US10YT=RR"
    eu_2y_ric: str = "DE2YT=RR"
    eu_10y_ric: str = "DE10YT=RR"
    history_count: int = 22


@dataclass(frozen=True)
class LsegResearchOverrides:
    fair_value_estimate: float | None = None
    ecb_ois_3m_change_bp: float = 0.0
    fed_ois_3m_change_bp: float = 0.0
    ecb_ois_1y_change_bp: float = 0.0
    fed_ois_1y_change_bp: float = 0.0
    eu_2y_yield_bp: float | None = None
    us_2y_yield_bp: float | None = None
    eu_10y_yield_bp: float | None = None
    us_10y_yield_bp: float | None = None
    eurusd_implied_vol_pct: float | None = None
    event_name: str = "Live market snapshot"
    hours_to_event: float = 999.0
    event_bias: float = 0.0
    notes: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, data: dict[str, Any] | None) -> "LsegResearchOverrides":
        if not data:
            return cls()
        return cls(
            fair_value_estimate=_to_optional_float(data.get("fair_value_estimate")),
            ecb_ois_3m_change_bp=float(data.get("ecb_ois_3m_change_bp", 0.0)),
            fed_ois_3m_change_bp=float(data.get("fed_ois_3m_change_bp", 0.0)),
            ecb_ois_1y_change_bp=float(data.get("ecb_ois_1y_change_bp", 0.0)),
            fed_ois_1y_change_bp=float(data.get("fed_ois_1y_change_bp", 0.0)),
            eu_2y_yield_bp=_to_optional_float(data.get("eu_2y_yield_bp")),
            us_2y_yield_bp=_to_optional_float(data.get("us_2y_yield_bp")),
            eu_10y_yield_bp=_to_optional_float(data.get("eu_10y_yield_bp")),
            us_10y_yield_bp=_to_optional_float(data.get("us_10y_yield_bp")),
            eurusd_implied_vol_pct=_to_optional_float(data.get("eurusd_implied_vol_pct")),
            event_name=str(data.get("event_name", "Live market snapshot")),
            hours_to_event=float(data.get("hours_to_event", 999.0)),
            event_bias=float(data.get("event_bias", 0.0)),
            notes=tuple(str(note) for note in data.get("notes", [])),
        )


class LsegWorkspaceAdapter:
    def __init__(self, config: LsegWorkspaceConfig) -> None:
        self.config = config

    def fetch_research_snapshot(
        self,
        overrides: LsegResearchOverrides | None = None,
    ) -> LSEGResearchSnapshot:
        active_overrides = overrides or LsegResearchOverrides()

        ld.open_session(app_key=self.config.app_key)
        try:
            snapshot = self._fetch_snapshot_table()
            history = ld.get_history(
                self.config.eurusd_ric,
                interval="1D",
                count=self.config.history_count,
            )
        finally:
            ld.close_session()

        spot_row = snapshot.loc[self.config.eurusd_ric]
        eurusd_spot = _mid_from_row(spot_row)
        if eurusd_spot is None:
            raise ValueError(f"LSEG did not return a usable spot quote for {self.config.eurusd_ric}.")

        eu_2y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.eu_2y_ric]),
            override_value=active_overrides.eu_2y_yield_bp,
            label="EU 2Y yield",
        )
        us_2y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.us_2y_ric]),
            override_value=active_overrides.us_2y_yield_bp,
            label="US 2Y yield",
        )
        eu_10y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.eu_10y_ric]),
            override_value=active_overrides.eu_10y_yield_bp,
            label="EU 10Y yield",
        )
        us_10y_yield_bp = self._resolve_yield(
            live_value=_yield_from_row(snapshot.loc[self.config.us_10y_ric]),
            override_value=active_overrides.us_10y_yield_bp,
            label="US 10Y yield",
        )

        fair_value_estimate = active_overrides.fair_value_estimate
        if fair_value_estimate is None:
            fair_value_estimate = eurusd_spot

        notes = list(active_overrides.notes)
        notes.append("Live EUR/USD spot and sovereign yields were fetched from LSEG Workspace.")
        if active_overrides.fair_value_estimate is None:
            notes.append("fair_value_estimate defaulted to live spot because no live fair-value model is wired yet.")
        if (
            active_overrides.ecb_ois_3m_change_bp == 0.0
            and active_overrides.fed_ois_3m_change_bp == 0.0
            and active_overrides.ecb_ois_1y_change_bp == 0.0
            and active_overrides.fed_ois_1y_change_bp == 0.0
        ):
            notes.append("OIS change inputs defaulted to 0.0bp; provide live overrides for thesis-grade policy inputs.")
        if active_overrides.hours_to_event == 999.0 and active_overrides.event_name == "Live market snapshot":
            notes.append("Event metadata is using neutral live defaults.")

        return LSEGResearchSnapshot(
            as_of=datetime.now(timezone.utc),
            eurusd_spot=eurusd_spot,
            fair_value_estimate=fair_value_estimate,
            ecb_ois_3m_change_bp=active_overrides.ecb_ois_3m_change_bp,
            fed_ois_3m_change_bp=active_overrides.fed_ois_3m_change_bp,
            ecb_ois_1y_change_bp=active_overrides.ecb_ois_1y_change_bp,
            fed_ois_1y_change_bp=active_overrides.fed_ois_1y_change_bp,
            eu_2y_yield_bp=eu_2y_yield_bp,
            us_2y_yield_bp=us_2y_yield_bp,
            eu_10y_yield_bp=eu_10y_yield_bp,
            us_10y_yield_bp=us_10y_yield_bp,
            eurusd_realized_vol_pct=self._compute_realized_vol(history),
            eurusd_implied_vol_pct=active_overrides.eurusd_implied_vol_pct,
            event_name=active_overrides.event_name,
            hours_to_event=active_overrides.hours_to_event,
            event_bias=active_overrides.event_bias,
            notes=tuple(notes),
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

    def _compute_realized_vol(self, history: pd.DataFrame) -> float:
        if "MID_PRICE" in history.columns:
            price_series = history["MID_PRICE"].dropna()
        elif {"BID", "ASK"}.issubset(history.columns):
            price_series = ((history["BID"] + history["ASK"]) / 2).dropna()
        elif "BID" in history.columns:
            price_series = history["BID"].dropna()
        else:
            raise ValueError("LSEG history response did not contain a usable price column for realized vol.")

        prices = [float(value) for value in price_series.tolist() if _to_optional_float(value) is not None]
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
        override_value: float | None,
        label: str,
    ) -> float:
        if live_value is not None:
            return live_value
        if override_value is not None:
            return override_value
        raise ValueError(f"{label} is unavailable from LSEG and no override was supplied.")
