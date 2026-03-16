from __future__ import annotations

from datetime import date, datetime, timezone

from short_eur_system import (
    GateApproval,
    GateApprovalAction,
    LSEGResearchSnapshot,
    IBKRExecutionSnapshot,
    ShortEurWorkflowEngine,
    TicketApproval,
    TicketApprovalAction,
    WorkflowConfig,
    build_feishu_text_message,
    build_run_bundle,
)


def _sample_lseg() -> LSEGResearchSnapshot:
    return LSEGResearchSnapshot(
        as_of=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        eurusd_spot=1.0820,
        fair_value_estimate=1.0685,
        ecb_ois_3m_change_bp=-18.0,
        fed_ois_3m_change_bp=4.0,
        ecb_ois_1y_change_bp=-22.0,
        fed_ois_1y_change_bp=2.0,
        eu_2y_yield_bp=185.0,
        us_2y_yield_bp=380.0,
        eu_10y_yield_bp=220.0,
        us_10y_yield_bp=395.0,
        eurusd_realized_vol_pct=7.2,
        eurusd_implied_vol_pct=8.6,
        event_name="ECB repricing after dovish CPI surprise",
        hours_to_event=18.0,
        event_bias=-0.75,
    )


def _sample_ibkr() -> IBKRExecutionSnapshot:
    return IBKRExecutionSnapshot(
        as_of=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
        front_contract="6EM6",
        expiry=date(2026, 6, 15),
        days_to_expiry=92,
        bid=1.0830,
        ask=1.0831,
        last=1.0830,
        bar_open=1.0845,
        bar_high=1.0848,
        bar_low=1.0829,
        bar_close=1.0830,
        session_vwap=1.0838,
    )


def test_feishu_bundle_contains_run_summary_and_payload() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
        gate_approval=GateApproval(action=GateApprovalAction.APPROVE),
        ticket_approval=TicketApproval(action=TicketApprovalAction.APPROVE),
    )

    bundle = build_run_bundle(result, run_type="us_primary_exec", run_id="run-001")

    assert bundle["run_summary"]["run_type"] == "us_primary_exec"
    assert bundle["run_summary"]["ticket_status"] == "ready"
    assert bundle["full_payload"]["regime_decision"]["regime_state"] == "short_eur_favorable"
    assert bundle["log_summary"]["new_log_count"] >= 1


def test_feishu_text_message_exposes_key_runtime_fields() -> None:
    result = ShortEurWorkflowEngine(WorkflowConfig()).run(
        research_snapshot=_sample_lseg(),
        execution_snapshot=_sample_ibkr(),
    )

    payload = build_feishu_text_message(result, run_type="research_main", run_id="run-002")

    assert payload["msg_type"] == "text"
    text = payload["content"]["text"]
    assert "Short EUR v1.5 | research_main" in text
    assert "regime_state: short_eur_favorable" in text
    assert "next_action: gate_approval_needed" in text
