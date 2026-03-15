from __future__ import annotations

import argparse
import json
from datetime import date, datetime
import os
from pathlib import Path

from .config import load_config
from .domain import (
    GateApproval,
    GateApprovalAction,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    ThesisState,
    TicketApproval,
    TicketApprovalAction,
)
from .engine import ShortEurWorkflowEngine
from .serialization import to_serializable


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Short EUR workflow.")
    parser.add_argument(
        "--config",
        default="config/defaults.toml",
        help="Path to workflow config TOML.",
    )
    parser.add_argument(
        "--input",
        default="examples/sample_payload.json",
        help="Path to JSON payload containing lseg and ibkr sections.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Fetch live research and execution data from LSEG and TWS instead of reading --input.",
    )
    parser.add_argument(
        "--live-overrides",
        help="Optional JSON file with research-layer overrides used in live mode.",
    )
    parser.add_argument(
        "--lseg-app-key",
        default=os.getenv("LSEG_APP_KEY"),
        help="LSEG Workspace application key. Defaults to $LSEG_APP_KEY.",
    )
    parser.add_argument(
        "--ibkr-host",
        default=os.getenv("IBKR_HOST", "127.0.0.1"),
        help="TWS / IB Gateway host. Defaults to $IBKR_HOST or 127.0.0.1.",
    )
    parser.add_argument(
        "--ibkr-port",
        type=int,
        default=int(os.getenv("IBKR_PORT", "7497")),
        help="TWS / IB Gateway port. Defaults to $IBKR_PORT or 7497.",
    )
    parser.add_argument(
        "--ibkr-client-id",
        type=int,
        default=int(os.getenv("IBKR_CLIENT_ID", "101")),
        help="TWS API client id. Defaults to $IBKR_CLIENT_ID or 101.",
    )
    parser.add_argument(
        "--ibkr-symbol",
        default=os.getenv("IBKR_SYMBOL", "EUR"),
        help="IBKR futures root symbol. Defaults to $IBKR_SYMBOL or EUR.",
    )
    parser.add_argument(
        "--ibkr-exchange",
        default=os.getenv("IBKR_EXCHANGE", "CME"),
        help="IBKR futures exchange. Defaults to $IBKR_EXCHANGE or CME.",
    )
    parser.add_argument(
        "--ibkr-currency",
        default=os.getenv("IBKR_CURRENCY", "USD"),
        help="IBKR contract currency. Defaults to $IBKR_CURRENCY or USD.",
    )
    parser.add_argument(
        "--ibkr-contract-month",
        default=os.getenv("IBKR_CONTRACT_MONTH"),
        help="Optional contract month like 202606 to bypass automatic front-contract resolution.",
    )
    parser.add_argument(
        "--fair-value-estimate",
        type=float,
        help="Optional live-mode override for the research fair value estimate.",
    )
    parser.add_argument(
        "--event-name",
        help="Optional live-mode override for the active event label.",
    )
    parser.add_argument(
        "--hours-to-event",
        type=float,
        help="Optional live-mode override for event timing in hours.",
    )
    parser.add_argument(
        "--event-bias",
        type=float,
        help="Optional live-mode override for event bias; negative values are EUR-bearish.",
    )
    parser.add_argument(
        "--previous-state",
        default=ThesisState.NEUTRAL.value,
        choices=[state.value for state in ThesisState],
        help="Previous thesis state for state-machine continuity.",
    )
    parser.add_argument(
        "--gate-action",
        choices=[action.value for action in GateApprovalAction],
        help="Optional gate approval action.",
    )
    parser.add_argument(
        "--ticket-action",
        choices=[action.value for action in TicketApprovalAction],
        help="Optional ticket approval action.",
    )
    return parser.parse_args()


def _load_live_override_mapping(args: argparse.Namespace) -> dict[str, object]:
    mapping: dict[str, object] = {}
    if args.live_overrides:
        payload = json.loads(Path(args.live_overrides).read_text())
        if "research" in payload:
            payload = payload["research"]
        elif "lseg" in payload:
            payload = payload["lseg"]
        if not isinstance(payload, dict):
            raise ValueError("Live overrides must be a JSON object, or expose one under research/lseg.")
        mapping.update(payload)

    cli_overrides = {
        "fair_value_estimate": args.fair_value_estimate,
        "event_name": args.event_name,
        "hours_to_event": args.hours_to_event,
        "event_bias": args.event_bias,
    }
    for key, value in cli_overrides.items():
        if value is not None:
            mapping[key] = value
    return mapping


def _load_payload(path: str | Path) -> tuple[LSEGResearchSnapshot, IBKRExecutionSnapshot]:
    payload = json.loads(Path(path).read_text())
    lseg = payload["lseg"]
    ibkr = payload["ibkr"]

    research_snapshot = LSEGResearchSnapshot(
        as_of=datetime.fromisoformat(lseg["as_of"]),
        eurusd_spot=lseg["eurusd_spot"],
        fair_value_estimate=lseg["fair_value_estimate"],
        ecb_ois_3m_change_bp=lseg["ecb_ois_3m_change_bp"],
        fed_ois_3m_change_bp=lseg["fed_ois_3m_change_bp"],
        ecb_ois_1y_change_bp=lseg["ecb_ois_1y_change_bp"],
        fed_ois_1y_change_bp=lseg["fed_ois_1y_change_bp"],
        eu_2y_yield_bp=lseg["eu_2y_yield_bp"],
        us_2y_yield_bp=lseg["us_2y_yield_bp"],
        eu_10y_yield_bp=lseg["eu_10y_yield_bp"],
        us_10y_yield_bp=lseg["us_10y_yield_bp"],
        eurusd_realized_vol_pct=lseg["eurusd_realized_vol_pct"],
        eurusd_implied_vol_pct=lseg.get("eurusd_implied_vol_pct"),
        event_name=lseg["event_name"],
        hours_to_event=lseg["hours_to_event"],
        event_bias=lseg["event_bias"],
        notes=tuple(lseg.get("notes", [])),
    )

    execution_snapshot = IBKRExecutionSnapshot(
        as_of=datetime.fromisoformat(ibkr["as_of"]),
        front_contract=ibkr["front_contract"],
        expiry=date.fromisoformat(ibkr["expiry"]),
        days_to_expiry=ibkr["days_to_expiry"],
        bid=ibkr["bid"],
        ask=ibkr["ask"],
        last=ibkr["last"],
        bar_open=ibkr["bar_open"],
        bar_high=ibkr["bar_high"],
        bar_low=ibkr["bar_low"],
        bar_close=ibkr["bar_close"],
        session_vwap=ibkr["session_vwap"],
        notes=tuple(ibkr.get("notes", [])),
    )
    return research_snapshot, execution_snapshot


def _load_live_payload(args: argparse.Namespace) -> tuple[LSEGResearchSnapshot, IBKRExecutionSnapshot]:
    from .adapters import (
        IBKRTwsAdapter,
        IBKRTwsConfig,
        LsegResearchOverrides,
        LsegWorkspaceAdapter,
        LsegWorkspaceConfig,
    )

    if not args.lseg_app_key:
        raise ValueError("Live mode requires --lseg-app-key or the LSEG_APP_KEY environment variable.")

    overrides = LsegResearchOverrides.from_mapping(_load_live_override_mapping(args))
    research_snapshot = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(app_key=args.lseg_app_key),
    ).fetch_research_snapshot(overrides=overrides)
    execution_snapshot = IBKRTwsAdapter(
        IBKRTwsConfig(
            host=args.ibkr_host,
            port=args.ibkr_port,
            client_id=args.ibkr_client_id,
            symbol=args.ibkr_symbol,
            exchange=args.ibkr_exchange,
            currency=args.ibkr_currency,
            contract_month=args.ibkr_contract_month,
        ),
    ).fetch_execution_snapshot()
    return research_snapshot, execution_snapshot


def main() -> None:
    args = _parse_args()
    config = load_config(args.config)
    if args.live:
        research_snapshot, execution_snapshot = _load_live_payload(args)
    else:
        research_snapshot, execution_snapshot = _load_payload(args.input)
    gate_approval = (
        GateApproval(action=GateApprovalAction(args.gate_action))
        if args.gate_action
        else None
    )
    ticket_approval = (
        TicketApproval(action=TicketApprovalAction(args.ticket_action))
        if args.ticket_action
        else None
    )
    engine = ShortEurWorkflowEngine(config)
    result = engine.run(
        research_snapshot=research_snapshot,
        execution_snapshot=execution_snapshot,
        previous_state=ThesisState(args.previous_state),
        gate_approval=gate_approval,
        ticket_approval=ticket_approval,
    )
    print(json.dumps(to_serializable(result), indent=2))


if __name__ == "__main__":
    main()
