from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from threading import Event, Thread
import itertools
import socket
import time
from typing import Any

from ibapi.client import EClient
from ibapi.comm import make_msg
from ibapi.contract import Contract, ContractDetails
from ibapi.ticktype import TickTypeEnum
from ibapi.wrapper import EWrapper

from ..domain import IBKRExecutionSnapshot


def _parse_expiry(last_trade_date_or_contract_month: str) -> date:
    normalized = (last_trade_date_or_contract_month or "")[:8]
    if len(normalized) != 8 or not normalized.isdigit():
        raise ValueError(f"Unsupported IBKR expiry format: {last_trade_date_or_contract_month!r}")
    return datetime.strptime(normalized, "%Y%m%d").date()


def _wait_for_api_banner(host: str, port: int, timeout_seconds: float) -> None:
    probe = socket.socket()
    probe.settimeout(timeout_seconds)
    try:
        probe.connect((host, port))
        probe.sendall(b"API\0" + make_msg("v157..178"))
        response = probe.recv(4096)
    finally:
        probe.close()
    if not response:
        raise TimeoutError(
            f"Connected to {host}:{port}, but it did not answer the IBKR API handshake."
        )


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class IBKRTwsConfig:
    host: str = "127.0.0.1"
    port: int = 7497
    client_id: int = 101
    symbol: str = "EUR"
    exchange: str = "CME"
    currency: str = "USD"
    contract_month: str | None = None
    timeout_seconds: float = 8.0
    history_duration: str = "1 D"
    bar_size: str = "1 min"


@dataclass(frozen=True)
class _ResolvedContractSelection:
    selected: ContractDetails
    ordered_candidates: tuple[ContractDetails, ...]
    selection_mode: str


class _IBKRSyncApp(EWrapper, EClient):
    def __init__(self) -> None:
        EClient.__init__(self, self)
        self.connected_event = Event()
        self.contract_detail_events: dict[int, Event] = {}
        self.contract_details_map: dict[int, list[ContractDetails]] = {}
        self.quote_events: dict[int, Event] = {}
        self.quote_values: dict[int, dict[str, float]] = {}
        self.history_events: dict[int, Event] = {}
        self.history_values: dict[int, list[Any]] = {}
        self.error_messages: list[tuple[int, int, str]] = []
        self._request_ids = itertools.count(1000)

    def next_request_id(self) -> int:
        return next(self._request_ids)

    def nextValidId(self, orderId: int) -> None:
        self.connected_event.set()

    def error(
        self,
        reqId: int,
        errorCode: int,
        errorString: str,
        advancedOrderRejectJson: str = "",
    ) -> None:
        self.error_messages.append((reqId, errorCode, errorString))
        if reqId in self.contract_detail_events and errorCode >= 2000:
            self.contract_detail_events[reqId].set()
        if reqId in self.quote_events and errorCode >= 2000:
            self.quote_events[reqId].set()
        if reqId in self.history_events and errorCode >= 2000:
            self.history_events[reqId].set()

    def contractDetails(self, reqId: int, contractDetails: ContractDetails) -> None:
        self.contract_details_map.setdefault(reqId, []).append(contractDetails)

    def contractDetailsEnd(self, reqId: int) -> None:
        self.contract_detail_events[reqId].set()

    def tickPrice(self, reqId: int, tickType: int, price: float, attrib: Any) -> None:
        label = TickTypeEnum.to_str(tickType)
        self.quote_values.setdefault(reqId, {})[label] = price

    def tickSnapshotEnd(self, reqId: int) -> None:
        self.quote_events[reqId].set()

    def historicalData(self, reqId: int, bar: Any) -> None:
        self.history_values.setdefault(reqId, []).append(bar)

    def historicalDataEnd(self, reqId: int, start: str, end: str) -> None:
        self.history_events[reqId].set()


class IBKRTwsAdapter:
    def __init__(self, config: IBKRTwsConfig) -> None:
        self.config = config

    def fetch_execution_snapshot(self) -> IBKRExecutionSnapshot:
        fetch_started_at = datetime.now(timezone.utc)
        _wait_for_api_banner(
            host=self.config.host,
            port=self.config.port,
            timeout_seconds=min(self.config.timeout_seconds, 2.0),
        )

        app = _IBKRSyncApp()
        app.connect(self.config.host, self.config.port, clientId=self.config.client_id)
        worker = Thread(target=app.run, daemon=True)
        worker.start()

        if not app.connected_event.wait(self.config.timeout_seconds):
            app.disconnect()
            raise TimeoutError("IBKR API handshake completed, but TWS never acknowledged the session.")

        try:
            contract_selection = self._resolve_contract_details(app)
            contract = contract_selection.selected.contract
            quote = self._fetch_quote_snapshot(app, contract)
            bars = self._fetch_historical_bars(app, contract)
        finally:
            app.disconnect()

        if not bars:
            raise ValueError("IBKR did not return any historical bars for the selected front contract.")

        latest_bar = bars[-1]
        vwap = self._compute_session_vwap(bars)
        bid = quote.get("BID")
        ask = quote.get("ASK")
        last = quote.get("LAST") or quote.get("DELAYED_LAST")
        live_quote_available = any(value is not None for value in (bid, ask, last))
        bid_ask_snapshot_available = bid is not None and ask is not None
        quote_fallback_used = False
        fallback_reason = None
        quote_fallback_type = "none"
        execution_price_reference = "bid_ask_mid"
        quote_reference_type = "live_bid_ask"
        quote_quality_status = "live"

        if bid is None and ask is None and last is None:
            quote_fallback_used = True
            last = latest_bar.close
            bid = latest_bar.close
            ask = latest_bar.close
            fallback_reason = "bid_ask_last_missing"
            quote_fallback_type = "historical_bar_close"
            execution_price_reference = "historical_bar_close"
            quote_reference_type = "historical_bar_close"
            quote_quality_status = "fallback_bar_close"
        elif bid is None and ask is not None:
            quote_fallback_used = True
            bid = last if last is not None else ask
            fallback_reason = "bid_missing"
            quote_fallback_type = "partial_live_quote"
            execution_price_reference = "synthetic_from_partial_live_quote"
            quote_reference_type = "partial_live_quote"
            quote_quality_status = "partial_live_quote"
        elif ask is None and bid is not None:
            quote_fallback_used = True
            ask = last if last is not None else bid
            fallback_reason = "ask_missing"
            quote_fallback_type = "partial_live_quote"
            execution_price_reference = "synthetic_from_partial_live_quote"
            quote_reference_type = "partial_live_quote"
            quote_quality_status = "partial_live_quote"
        elif bid is None and ask is None and last is not None:
            quote_fallback_used = True
            bid = last
            ask = last
            fallback_reason = "bid_ask_missing_last_only"
            quote_fallback_type = "live_last_only"
            execution_price_reference = "last_trade"
            quote_reference_type = "live_last_only"
            quote_quality_status = "last_only"
        if last is None and bid is not None and ask is not None:
            last = (bid + ask) / 2
            if quote_reference_type == "live_bid_ask":
                execution_price_reference = "bid_ask_mid"
                quote_quality_status = "live_bid_ask_midpoint"

        expiry = _parse_expiry(contract.lastTradeDateOrContractMonth)
        as_of = datetime.now(timezone.utc)
        candidate_contracts = tuple(
            {
                "local_symbol": detail.contract.localSymbol or detail.contract.symbol,
                "symbol": detail.contract.symbol,
                "expiry": _parse_expiry(detail.contract.lastTradeDateOrContractMonth),
                "last_trade_date_or_contract_month": detail.contract.lastTradeDateOrContractMonth,
            }
            for detail in contract_selection.ordered_candidates
        )
        notes = [
            f"Live execution snapshot from TWS {self.config.host}:{self.config.port}.",
            f"Resolved front contract = {contract.localSymbol or contract.symbol}.",
        ]
        missing_fields: list[str] = []
        if quote_fallback_used:
            notes.append(
                "IBKR quote fallback was applied."
                f" type={quote_fallback_type}; reason={fallback_reason}; reference={execution_price_reference}."
            )
            missing_fields.extend(["bid", "ask", "last"])

        fetch_log = {
            "adapter_name": "IBKRTwsAdapter",
            "source_tag": "IBKR",
            "requested_fields": [
                "front_contract",
                "expiry",
                "days_to_expiry",
                "bid",
                "ask",
                "last",
                "bar_open",
                "bar_high",
                "bar_low",
                "bar_close",
                "session_vwap",
            ],
            "returned_fields": [
                "front_contract",
                "expiry",
                "days_to_expiry",
                "bid",
                "ask",
                "last",
                "bar_open",
                "bar_high",
                "bar_low",
                "bar_close",
                "session_vwap",
            ],
            "missing_fields": sorted(set(missing_fields)),
            "as_of": as_of.isoformat(),
            "latency_seconds": max(0.0, (as_of - fetch_started_at).total_seconds()),
            "mode": "live",
            "ibkr_host": self.config.host,
            "ibkr_port": self.config.port,
            "candidate_contracts": [
                {
                    "local_symbol": item["local_symbol"],
                    "symbol": item["symbol"],
                    "expiry": item["expiry"].isoformat(),
                    "last_trade_date_or_contract_month": item["last_trade_date_or_contract_month"],
                }
                for item in candidate_contracts
            ],
            "contract_selection_mode": contract_selection.selection_mode,
            "live_quote_available": live_quote_available,
            "bid_ask_snapshot_available": bid_ask_snapshot_available,
            "quote_reference_type": quote_reference_type,
            "quote_quality_status": quote_quality_status,
            "fallback_applied": quote_fallback_used,
            "fallback_reason": fallback_reason,
            "quote_fallback_type": quote_fallback_type,
            "execution_price_reference": execution_price_reference,
        }
        return IBKRExecutionSnapshot(
            as_of=as_of,
            front_contract=contract.localSymbol or contract.symbol,
            expiry=expiry,
            days_to_expiry=max(0, (expiry - as_of.date()).days),
            bid=bid if bid is not None else latest_bar.close,
            ask=ask if ask is not None else latest_bar.close,
            last=last if last is not None else latest_bar.close,
            bar_open=latest_bar.open,
            bar_high=latest_bar.high,
            bar_low=latest_bar.low,
            bar_close=latest_bar.close,
            session_vwap=vwap,
            candidate_contracts=candidate_contracts,
            contract_selection_mode=contract_selection.selection_mode,
            selected_contract=contract.localSymbol or contract.symbol,
            selected_contract_expiry=expiry,
            live_quote_available=live_quote_available,
            bid_ask_snapshot_available=bid_ask_snapshot_available,
            quote_reference_type=quote_reference_type,
            quote_quality_status=quote_quality_status,
            fallback_applied=quote_fallback_used,
            fallback_reason=fallback_reason,
            execution_price_reference=execution_price_reference,
            notes=tuple(notes),
            source_tag="IBKR",
            data_mode="live",
            fetch_log=fetch_log,
        )

    def _resolve_contract_details(self, app: _IBKRSyncApp) -> _ResolvedContractSelection:
        request_id = app.next_request_id()
        app.contract_detail_events[request_id] = Event()
        query = Contract()
        query.symbol = self.config.symbol
        query.secType = "FUT"
        query.exchange = self.config.exchange
        query.currency = self.config.currency
        if self.config.contract_month:
            query.lastTradeDateOrContractMonth = self.config.contract_month

        app.reqContractDetails(request_id, query)
        if not app.contract_detail_events[request_id].wait(self.config.timeout_seconds):
            raise TimeoutError("Timed out while resolving the IBKR futures contract.")

        details = app.contract_details_map.get(request_id, [])
        if not details:
            raise ValueError("IBKR returned no contract details for the configured futures symbol.")

        ordered = tuple(
            sorted(
                details,
                key=lambda detail: _parse_expiry(detail.contract.lastTradeDateOrContractMonth),
            )
        )
        if self.config.contract_month:
            return _ResolvedContractSelection(
                selected=details[0],
                ordered_candidates=ordered,
                selection_mode="explicit_contract_month",
            )

        today = datetime.now(timezone.utc).date()
        for detail in ordered:
            if _parse_expiry(detail.contract.lastTradeDateOrContractMonth) >= today:
                return _ResolvedContractSelection(
                    selected=detail,
                    ordered_candidates=ordered,
                    selection_mode="expiry_ascending_first_non_expired",
                )
        return _ResolvedContractSelection(
            selected=ordered[0],
            ordered_candidates=ordered,
            selection_mode="expiry_ascending_fallback_oldest",
        )

    def _fetch_quote_snapshot(self, app: _IBKRSyncApp, contract: Contract) -> dict[str, float]:
        request_id = app.next_request_id()
        app.reqMarketDataType(3)
        app.reqMktData(request_id, contract, "", False, False, [])
        deadline = time.time() + self.config.timeout_seconds
        while time.time() < deadline:
            values = {
                field: value
                for field, value in app.quote_values.get(request_id, {}).items()
                if _safe_float(value) is not None and value > 0
            }
            if any(field in values for field in ("BID", "ASK", "LAST", "DELAYED_LAST", "CLOSE")):
                app.cancelMktData(request_id)
                return values
            time.sleep(0.1)
        app.cancelMktData(request_id)
        return {
            field: value
            for field, value in app.quote_values.get(request_id, {}).items()
            if _safe_float(value) is not None and value > 0
        }

    def _fetch_historical_bars(self, app: _IBKRSyncApp, contract: Contract) -> list[Any]:
        request_id = app.next_request_id()
        app.history_events[request_id] = Event()
        app.reqHistoricalData(
            request_id,
            contract,
            "",
            self.config.history_duration,
            self.config.bar_size,
            "TRADES",
            0,
            1,
            False,
            [],
        )
        if not app.history_events[request_id].wait(self.config.timeout_seconds):
            app.cancelHistoricalData(request_id)
            raise TimeoutError("Timed out while waiting for IBKR historical bars.")
        return app.history_values.get(request_id, [])

    def _compute_session_vwap(self, bars: list[Any]) -> float:
        weighted_notional = 0.0
        total_volume = 0.0
        latest_average = None
        for bar in bars:
            average = _safe_float(getattr(bar, "average", None))
            volume = _safe_float(getattr(bar, "volume", None))
            if average is not None:
                latest_average = average
            if average is None or volume is None or volume <= 0:
                continue
            weighted_notional += average * volume
            total_volume += volume

        if total_volume > 0:
            return weighted_notional / total_volume
        if latest_average is not None:
            return latest_average
        return bars[-1].close
