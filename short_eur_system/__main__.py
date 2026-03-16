from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
import os
from pathlib import Path
import sys

from .config import WorkflowConfig, load_config
from .domain import (
    EpisodeState,
    EventOverride,
    EventOverrideReasonCode,
    GateApproval,
    GateApprovalAction,
    IBKRExecutionSnapshot,
    LSEGResearchSnapshot,
    TicketApproval,
    TicketApprovalAction,
)
from .engine import ShortEurWorkflowEngine
from .runtime_errors import WorkflowRuntimeError
from .serialization import to_serializable
from .structured_logging import build_log_event


_LEGACY_PREVIOUS_STATE_MAP = {
    "REPRICING_START": EpisodeState.POLICY_REPRICING_START,
    "THESIS_EXHAUSTED": EpisodeState.EPISODE_EXHAUSTED,
    "THESIS_INVALIDATED": EpisodeState.EPISODE_INVALIDATED,
    "POLICY_OVERSHOOT": EpisodeState.EVENT_SHOCK,
}
_REPLAY_LOADER_NAME = "ReplayPayloadLoader"
_EVENT_OVERRIDE_ALLOWED_FIELDS = {
    "enabled",
    "event_name",
    "event_time_utc",
    "hours_to_event",
    "event_bias",
    "source_type",
    "reason_code",
    "entered_by",
    "entered_at",
    "expires_at",
}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Short EUR workflow.")
    parser.add_argument(
        "--config",
        default="config/defaults.toml",
        help="Path to workflow config TOML.",
    )
    parser.add_argument(
        "--mode",
        choices=("live", "replay"),
        default="live",
        help="Runtime mode. Defaults to live; use replay only for fixtures and backtests.",
    )
    parser.add_argument(
        "--input",
        help="Path to a replay JSON payload containing lseg and ibkr sections. Required in replay mode only.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--event-override",
        help="Optional JSON file containing the single allowed live exception object: event_override.",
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
        "--ecb-ois-3m-ric",
        default=os.getenv("ECB_OIS_3M_RIC"),
        help="Optional live LSEG RIC config for ECB 3M OIS. Defaults to $ECB_OIS_3M_RIC or config/defaults.toml.",
    )
    parser.add_argument(
        "--fed-ois-3m-ric",
        default=os.getenv("FED_OIS_3M_RIC"),
        help="Optional live LSEG RIC config for Fed 3M OIS. Defaults to $FED_OIS_3M_RIC or config/defaults.toml.",
    )
    parser.add_argument(
        "--ecb-ois-1y-ric",
        default=os.getenv("ECB_OIS_1Y_RIC"),
        help="Optional live LSEG RIC config for ECB 1Y OIS. Defaults to $ECB_OIS_1Y_RIC or config/defaults.toml.",
    )
    parser.add_argument(
        "--fed-ois-1y-ric",
        default=os.getenv("FED_OIS_1Y_RIC"),
        help="Optional live LSEG RIC config for Fed 1Y OIS. Defaults to $FED_OIS_1Y_RIC or config/defaults.toml.",
    )
    parser.add_argument(
        "--eurusd-iv-ric",
        default=os.getenv("EURUSD_IV_RIC"),
        help="Required live LSEG RIC config for EUR/USD implied vol. Defaults to $EURUSD_IV_RIC or config/defaults.toml.",
    )
    parser.add_argument(
        "--previous-state",
        choices=sorted({state.value for state in EpisodeState} | set(_LEGACY_PREVIOUS_STATE_MAP)),
        help="Optional previous episode state for state-machine continuity. Legacy v1 state labels are still accepted.",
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


def _load_payload_mapping(path: str | Path) -> dict[str, object]:
    return json.loads(Path(path).read_text())


def _parse_iso_datetime_utc(raw: object, *, field_name: str) -> datetime:
    parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ValueError(f"{field_name} must be an ISO-8601 UTC timestamp.")
    return parsed


def _load_event_override(
    path: str | Path | None,
    *,
    config: WorkflowConfig,
    now: datetime | None = None,
) -> EventOverride | None:
    if path is None:
        return None

    payload = _load_payload_mapping(path)
    if "event_override" in payload:
        payload = payload["event_override"]
    if not isinstance(payload, dict):
        raise ValueError("Event Override file must contain a JSON object or an event_override object.")

    unknown_fields = sorted(set(payload) - _EVENT_OVERRIDE_ALLOWED_FIELDS)
    if unknown_fields:
        raise ValueError(
            "Event Override contains unsupported fields: "
            + ", ".join(unknown_fields)
            + ". Only event bridge fields are allowed."
        )

    if not bool(payload.get("enabled", False)):
        return None

    reference_now = now or datetime.now(timezone.utc)
    event_time_utc = _parse_iso_datetime_utc(payload["event_time_utc"], field_name="event_time_utc")
    entered_at = _parse_iso_datetime_utc(payload["entered_at"], field_name="entered_at")
    expires_at = _parse_iso_datetime_utc(payload["expires_at"], field_name="expires_at")
    event_name = str(payload["event_name"]).strip()
    entered_by = str(payload["entered_by"]).strip()
    hours_to_event = float(payload["hours_to_event"])
    event_bias = float(payload["event_bias"])
    source_type = str(payload["source_type"]).strip()

    if not event_name:
        raise ValueError("Event Override requires a non-empty event_name.")
    if len(event_name) > config.event_override_name_max_length:
        raise ValueError(
            f"event_name is too long for audit-safe usage; max length is {config.event_override_name_max_length}."
        )
    if source_type != "manual_bridge":
        raise ValueError("Event Override source_type must be manual_bridge.")
    if not entered_by:
        raise ValueError("Event Override requires entered_by.")
    if expires_at <= reference_now:
        raise ValueError("Event Override expired and cannot be applied.")
    if expires_at <= entered_at:
        raise ValueError("Event Override expires_at must be later than entered_at.")
    if event_bias < config.event_override_min_bias or event_bias > config.event_override_max_bias:
        raise ValueError(
            f"event_bias must stay within [{config.event_override_min_bias}, {config.event_override_max_bias}]."
        )

    derived_hours_to_event = (event_time_utc - reference_now).total_seconds() / 3600.0
    if abs(derived_hours_to_event - hours_to_event) > config.event_override_hours_tolerance:
        raise ValueError(
            "Event Override hours_to_event is inconsistent with event_time_utc beyond the allowed tolerance."
        )

    return EventOverride(
        enabled=True,
        event_name=event_name,
        event_time_utc=event_time_utc,
        hours_to_event=hours_to_event,
        event_bias=event_bias,
        source_type=source_type,
        reason_code=EventOverrideReasonCode(str(payload["reason_code"])),
        entered_by=entered_by,
        entered_at=entered_at,
        expires_at=expires_at,
    )


def _build_replay_fetch_log(
    *,
    section_name: str,
    source_tag: str,
    payload: dict[str, object],
    source_path: Path,
) -> dict[str, object]:
    field_names = sorted(payload.keys())
    return {
        "adapter_name": _REPLAY_LOADER_NAME,
        "source_tag": source_tag,
        "requested_fields": field_names,
        "returned_fields": field_names,
        "missing_fields": [],
        "as_of": str(payload["as_of"]),
        "latency_seconds": 0.0,
        "mode": "replay",
        "payload_section": section_name,
        "input_path": str(source_path),
    }


def _build_research_snapshot(
    payload: dict[str, object],
    *,
    source_path: Path,
) -> LSEGResearchSnapshot:
    source_tag = str(payload.get("source_tag", "LSEG"))
    data_mode = str(payload.get("data_mode", "replay"))
    return LSEGResearchSnapshot(
        as_of=datetime.fromisoformat(str(payload["as_of"])),
        eurusd_spot=float(payload["eurusd_spot"]),
        fair_value_estimate=float(payload["fair_value_estimate"]),
        ecb_ois_3m_change_bp=float(payload["ecb_ois_3m_change_bp"]),
        fed_ois_3m_change_bp=float(payload["fed_ois_3m_change_bp"]),
        ecb_ois_1y_change_bp=float(payload["ecb_ois_1y_change_bp"]),
        fed_ois_1y_change_bp=float(payload["fed_ois_1y_change_bp"]),
        eu_2y_yield_bp=float(payload["eu_2y_yield_bp"]),
        us_2y_yield_bp=float(payload["us_2y_yield_bp"]),
        eu_10y_yield_bp=float(payload["eu_10y_yield_bp"]),
        us_10y_yield_bp=float(payload["us_10y_yield_bp"]),
        eurusd_realized_vol_pct=float(payload["eurusd_realized_vol_pct"]),
        eurusd_implied_vol_pct=(
            None if payload.get("eurusd_implied_vol_pct") is None else float(payload["eurusd_implied_vol_pct"])
        ),
        event_name=str(payload["event_name"]),
        hours_to_event=float(payload["hours_to_event"]),
        event_bias=float(payload["event_bias"]),
        notes=tuple(payload.get("notes", [])),
        source_tag=source_tag,
        data_mode=data_mode,
        fetch_log=payload.get("fetch_log")
        or _build_replay_fetch_log(
            section_name="lseg",
            source_tag=source_tag,
            payload=payload,
            source_path=source_path,
        ),
    )


def _build_execution_snapshot(
    payload: dict[str, object],
    *,
    source_path: Path,
) -> IBKRExecutionSnapshot:
    source_tag = str(payload.get("source_tag", "IBKR"))
    data_mode = str(payload.get("data_mode", "replay"))
    return IBKRExecutionSnapshot(
        as_of=datetime.fromisoformat(str(payload["as_of"])),
        front_contract=str(payload["front_contract"]),
        expiry=date.fromisoformat(str(payload["expiry"])),
        days_to_expiry=int(payload["days_to_expiry"]),
        bid=float(payload["bid"]),
        ask=float(payload["ask"]),
        last=float(payload["last"]),
        bar_open=float(payload["bar_open"]),
        bar_high=float(payload["bar_high"]),
        bar_low=float(payload["bar_low"]),
        bar_close=float(payload["bar_close"]),
        session_vwap=float(payload["session_vwap"]),
        notes=tuple(payload.get("notes", [])),
        source_tag=source_tag,
        data_mode=data_mode,
        fetch_log=payload.get("fetch_log")
        or _build_replay_fetch_log(
            section_name="ibkr",
            source_tag=source_tag,
            payload=payload,
            source_path=source_path,
        ),
    )


def _load_payload(path: str | Path) -> tuple[LSEGResearchSnapshot, IBKRExecutionSnapshot]:
    source_path = Path(path)
    payload = _load_payload_mapping(source_path)
    return (
        _build_research_snapshot(payload["lseg"], source_path=source_path),
        _build_execution_snapshot(payload["ibkr"], source_path=source_path),
    )


def _load_live_payload(
    args: argparse.Namespace,
    *,
    workflow_config: WorkflowConfig,
    event_override: EventOverride | None,
) -> tuple[LSEGResearchSnapshot, IBKRExecutionSnapshot]:
    if not args.lseg_app_key:
        raise ValueError("Live mode requires --lseg-app-key or the LSEG_APP_KEY environment variable.")

    try:
        from .adapters.ibkr_tws import IBKRTwsAdapter, IBKRTwsConfig
    except ModuleNotFoundError as exc:
        if exc.name == "ibapi":
            raise ImportError(
                "Live mode requires the IBKR Python API package `ibapi`. Install it before using TWS / IB Gateway ingestion."
            ) from exc
        raise

    from .adapters.lseg_workspace import LsegWorkspaceAdapter, LsegWorkspaceConfig

    research_snapshot = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key=args.lseg_app_key,
            manual_fair_value_estimate=workflow_config.manual_fair_value_estimate,
            eur_ois_3m_ric=args.ecb_ois_3m_ric,
            usd_ois_3m_ric=args.fed_ois_3m_ric,
            eur_ois_1y_ric=args.ecb_ois_1y_ric,
            usd_ois_1y_ric=args.fed_ois_1y_ric,
            eurusd_iv_ric=args.eurusd_iv_ric,
        ),
    ).fetch_research_snapshot(event_override=event_override)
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


def _resolve_runtime_mode(args: argparse.Namespace) -> str:
    if args.live and args.mode == "replay":
        raise SystemExit("--live cannot be combined with --mode replay.")

    mode = "live" if args.live else args.mode
    if mode == "replay" and not args.input:
        raise SystemExit("--mode replay requires --input.")
    if mode == "live" and args.input:
        raise SystemExit("--input is only supported in --mode replay.")
    if mode == "replay" and args.event_override:
        raise SystemExit("--event-override is only supported in live mode.")
    return mode


def _parse_previous_state(value: str | None) -> EpisodeState | None:
    if value is None:
        return None
    if value in _LEGACY_PREVIOUS_STATE_MAP:
        return _LEGACY_PREVIOUS_STATE_MAP[value]
    return EpisodeState(value)


def _apply_live_ric_defaults(args: argparse.Namespace, config: WorkflowConfig) -> None:
    if args.ecb_ois_3m_ric is None:
        args.ecb_ois_3m_ric = config.ecb_ois_3m_ric
    if args.fed_ois_3m_ric is None:
        args.fed_ois_3m_ric = config.fed_ois_3m_ric
    if args.ecb_ois_1y_ric is None:
        args.ecb_ois_1y_ric = config.ecb_ois_1y_ric
    if args.fed_ois_1y_ric is None:
        args.fed_ois_1y_ric = config.fed_ois_1y_ric
    if args.eurusd_iv_ric is None:
        args.eurusd_iv_ric = config.eurusd_iv_ric


def main() -> None:
    try:
        args = _parse_args()
        runtime_mode = _resolve_runtime_mode(args)
        config = load_config(args.config)
        _apply_live_ric_defaults(args, config)
        event_override = _load_event_override(args.event_override, config=config)

        previous_state = _parse_previous_state(args.previous_state)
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

        if runtime_mode == "live":
            research_snapshot, execution_snapshot = _load_live_payload(
                args,
                workflow_config=config,
                event_override=event_override,
            )
        else:
            research_snapshot, execution_snapshot = _load_payload(args.input)

        engine = ShortEurWorkflowEngine(config)
        result = engine.run(
            research_snapshot=research_snapshot,
            execution_snapshot=execution_snapshot,
            previous_state=previous_state,
            gate_approval=gate_approval,
            ticket_approval=ticket_approval,
        )
        print(json.dumps(to_serializable(result), indent=2))
    except WorkflowRuntimeError as exc:
        event = build_log_event(
            module_name=exc.module_name,
            source_tag=exc.source_tag,
            event_type="runtime_error",
            payload={
                **exc.payload,
                "blocking": exc.blocking,
                "degraded_mode": exc.degraded_mode,
                "reason": exc.error_message,
            },
            error_code=exc.error_code,
            degraded_mode="blocking" if exc.blocking else "degraded",
        )
        print(event.to_json(), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
