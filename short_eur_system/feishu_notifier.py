from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any
from urllib import request

from .domain import TicketStatus, WorkflowResult, WorkflowStatus
from .serialization import to_serializable


def build_run_summary(
    result: WorkflowResult,
    *,
    run_type: str = "manual_run",
    run_id: str | None = None,
) -> dict[str, Any]:
    ticket_status = _ticket_status(result)
    return {
        "run_id": run_id or datetime.now(timezone.utc).isoformat(),
        "run_type": run_type,
        "regime_state": result.regime_decision.regime_state.value,
        "episode_state": result.episode_snapshot.episode_state.value,
        "watchlist_status": result.watchlist_item.watchlist_status.value,
        "overall_gate": result.gatekeeping_decision.overall_gate.value,
        "suggested_tier": result.gatekeeping_decision.suggested_tier.value,
        "ticket_status": ticket_status,
        "key_reason": _key_reason(result),
        "next_action": _next_action(result),
    }


def build_run_bundle(
    result: WorkflowResult,
    *,
    run_type: str = "manual_run",
    run_id: str | None = None,
) -> dict[str, Any]:
    return {
        "run_summary": build_run_summary(result, run_type=run_type, run_id=run_id),
        "full_payload": to_serializable(result),
        "log_summary": {
            "new_log_count": len(result.audit_trail),
            "has_override": any("override" in entry.module.lower() for entry in result.audit_trail),
            "has_blocking": result.status == WorkflowStatus.REJECTED,
            "has_degraded_mode": result.market_context.basis_deviation_flag
            or result.market_context.research_stale
            or result.market_context.execution_stale,
        },
    }


def build_feishu_text_message(
    result: WorkflowResult,
    *,
    run_type: str = "manual_run",
    title: str | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    bundle = build_run_bundle(result, run_type=run_type, run_id=run_id)
    summary = bundle["run_summary"]
    headline = title or f"Short EUR v1.5 | {run_type}"
    text = "\n".join(
        [
            headline,
            f"run_id: {summary['run_id']}",
            f"regime_state: {summary['regime_state']}",
            f"episode_state: {summary['episode_state']}",
            f"watchlist_status: {summary['watchlist_status']}",
            f"overall_gate: {summary['overall_gate']}",
            f"suggested_tier: {summary['suggested_tier']}",
            f"ticket_status: {summary['ticket_status']}",
            f"next_action: {summary['next_action']}",
            f"key_reason: {summary['key_reason']}",
        ]
    )
    return {
        "msg_type": "text",
        "content": {
            "text": text,
        },
    }


def send_feishu_webhook(webhook_url: str, payload: dict[str, Any], *, timeout: float = 10.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as response:
        body = response.read().decode("utf-8")
    if not body:
        return {}
    return json.loads(body)


def _ticket_status(result: WorkflowResult) -> str:
    if result.execution_risk_ticket is None:
        return "blocked" if result.status == WorkflowStatus.REJECTED else "none"
    if result.execution_risk_ticket.status == TicketStatus.PENDING_APPROVAL:
        return "draft"
    if result.execution_risk_ticket.status == TicketStatus.APPROVED:
        return "ready"
    return "blocked"


def _key_reason(result: WorkflowResult) -> str:
    if result.execution_risk_ticket is not None:
        return result.gatekeeping_decision.final_gate_note_auto
    return result.episode_snapshot.state_transition_reason


def _next_action(result: WorkflowResult) -> str:
    if result.status == WorkflowStatus.WAITING_GATE_APPROVAL:
        return "gate_approval_needed"
    if result.status == WorkflowStatus.WAITING_TICKET_APPROVAL:
        return "ticket_approval_needed"
    if result.status == WorkflowStatus.READY_FOR_EXECUTION:
        return "ready"
    if result.watchlist_item.watchlist_status.value == "off":
        return "observe"
    return "blocked"
