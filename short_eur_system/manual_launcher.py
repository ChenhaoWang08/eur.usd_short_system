from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .__main__ import (
    _LEGACY_PREVIOUS_STATE_MAP,
    _MANUAL_LOADER_NAME,
    _load_local_env_file,
    _load_payload,
    _parse_previous_state,
)
from .config import load_config
from .domain import (
    EpisodeState,
    GateApproval,
    GateApprovalAction,
    SuggestedTier,
    TicketApproval,
    TicketApprovalAction,
)
from .engine import ShortEurWorkflowEngine
from .feishu_notifier import build_feishu_text_message, send_feishu_webhook
from .runtime_errors import WorkflowRuntimeError
from .serialization import to_operator_view, to_serializable
from .structured_logging import build_log_event


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Short EUR workflow from a manually supplied JSON payload.")
    parser.add_argument(
        "--config",
        default="config/defaults.toml",
        help="Path to workflow config TOML.",
    )
    parser.add_argument(
        "--input",
        default="examples/sample_payload.json",
        help="Path to the manual JSON payload containing lseg and ibkr sections.",
    )
    parser.add_argument(
        "--output",
        help="Optional path to write the JSON result artifact.",
    )
    parser.add_argument(
        "--previous-state",
        choices=sorted({state.value for state in EpisodeState} | set(_LEGACY_PREVIOUS_STATE_MAP)),
        help="Optional previous episode state for continuity handling.",
    )
    parser.add_argument(
        "--gate-action",
        choices=[action.value for action in GateApprovalAction],
        help="Optional gate approval action.",
    )
    parser.add_argument(
        "--approved-tier",
        choices=[SuggestedTier.STARTER.value, SuggestedTier.HALF.value],
        help="Optional approved tier when supplying a gate action.",
    )
    parser.add_argument(
        "--ticket-action",
        choices=[action.value for action in TicketApprovalAction],
        help="Optional ticket approval action.",
    )
    parser.add_argument(
        "--feishu-webhook",
        help="Optional Feishu webhook URL. When provided, the launcher will post a text summary after the run.",
    )
    parser.add_argument(
        "--feishu-run-type",
        default="manual_run",
        help="Run type label used in the optional Feishu summary.",
    )
    parser.add_argument(
        "--feishu-title",
        help="Optional Feishu message title override.",
    )
    parser.add_argument(
        "--feishu-timeout",
        type=float,
        default=10.0,
        help="Webhook timeout in seconds for optional Feishu delivery.",
    )
    parser.add_argument(
        "--no-metadata",
        action="store_true",
        help="Strip observability, provenance, and contract metadata from stdout JSON.",
    )
    return parser.parse_args()


def _validate_args(args: argparse.Namespace) -> None:
    if args.approved_tier and not args.gate_action:
        raise SystemExit("--approved-tier requires --gate-action.")
    if args.ticket_action and not args.gate_action:
        raise SystemExit("--ticket-action requires --gate-action.")
    if args.gate_action == GateApprovalAction.REJECT.value and args.approved_tier:
        raise SystemExit("--approved-tier cannot be combined with --gate-action reject.")
    if args.gate_action == GateApprovalAction.DOWNGRADE.value and args.approved_tier == SuggestedTier.HALF.value:
        raise SystemExit("--gate-action downgrade cannot keep approved tier as half.")


def _build_gate_approval(args: argparse.Namespace) -> GateApproval | None:
    if not args.gate_action:
        return None
    approved_tier = SuggestedTier(args.approved_tier) if args.approved_tier else None
    return GateApproval(
        action=GateApprovalAction(args.gate_action),
        approved_tier=approved_tier,
    )


def _build_ticket_approval(args: argparse.Namespace) -> TicketApproval | None:
    if not args.ticket_action:
        return None
    return TicketApproval(action=TicketApprovalAction(args.ticket_action))


def main() -> None:
    try:
        _load_local_env_file(Path(".env.manual"))
        _load_local_env_file(Path(".env.live"))
        args = _parse_args()
        _validate_args(args)

        config = load_config(args.config)
        previous_state = _parse_previous_state(args.previous_state)
        gate_approval = _build_gate_approval(args)
        ticket_approval = _build_ticket_approval(args)
        research_snapshot, execution_snapshot = _load_payload(
            args.input,
            loader_name=_MANUAL_LOADER_NAME,
            data_mode="manual",
        )

        result = ShortEurWorkflowEngine(config).run(
            research_snapshot=research_snapshot,
            execution_snapshot=execution_snapshot,
            previous_state=previous_state,
            gate_approval=gate_approval,
            ticket_approval=ticket_approval,
        )
        output_payload = to_operator_view(result) if args.no_metadata else to_serializable(result)
        rendered = json.dumps(output_payload, indent=2)

        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(f"{rendered}\n")

        print(rendered)

        if args.feishu_webhook:
            feishu_payload = build_feishu_text_message(
                result,
                run_type=args.feishu_run_type,
                title=args.feishu_title,
            )
            send_feishu_webhook(
                args.feishu_webhook,
                feishu_payload,
                timeout=args.feishu_timeout,
            )
    except WorkflowRuntimeError as exc:
        error_contract_payload = to_serializable(exc.error_contract_payload())
        event = build_log_event(
            module_name=exc.module_name,
            source_tag=exc.source_tag,
            event_type="runtime_error",
            payload={
                **exc.payload,
                "blocking": exc.blocking,
                "degraded_mode": exc.degraded_mode,
                "reason": exc.error_message,
                "error_contract": error_contract_payload,
            },
            error_code=exc.error_code,
            degraded_mode="blocking" if exc.blocking else "degraded",
            error_contract=error_contract_payload,
        )
        print(event.to_json(), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
