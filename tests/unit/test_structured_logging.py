from __future__ import annotations

from datetime import date, datetime, timezone
import io
import json

from short_eur_system.runtime_errors import ERROR_CONTRACT_VERSION, WorkflowRuntimeError
from short_eur_system.structured_logging import (
    build_log_event,
    configure_structured_logger,
    emit_structured_log,
)
from short_eur_system.serialization import to_serializable


def test_build_log_event_includes_required_fields() -> None:
    event = build_log_event(
        module_name="M2 Episode State Machine",
        source_tag="unit_test",
        event_type="episode_state_transition_log",
        payload={"previous_state": "EPISODE_IDLE", "new_state": "MISPRICING_WINDOW"},
        regime_version_id="regime-001",
        episode_version_id="episode-001",
        degraded_mode="ssot_pending",
        error_code="E_SAMPLE",
        timestamp=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
    )

    payload = event.as_dict()
    assert payload["timestamp"] == "2026-03-15T08:00:00+00:00"
    assert payload["module_name"] == "M2 Episode State Machine"
    assert payload["regime_version_id"] == "regime-001"
    assert payload["episode_version_id"] == "episode-001"
    assert payload["source_tag"] == "unit_test"
    assert payload["event_type"] == "episode_state_transition_log"
    assert payload["payload"]["new_state"] == "MISPRICING_WINDOW"
    assert payload["error_code"] == "E_SAMPLE"
    assert payload["degraded_mode"] == "ssot_pending"


def test_emit_structured_log_writes_json_line() -> None:
    stream = io.StringIO()
    logger = configure_structured_logger("short_eur_test_logger", stream=stream)
    event = build_log_event(
        module_name="M5 Final Gatekeeping Engine",
        source_tag="unit_test",
        event_type="gate_decision_log",
        payload={"overall_gate": "amber", "suggested_tier": "tier_3"},
        timestamp=datetime(2026, 3, 15, 8, 1, tzinfo=timezone.utc),
    )

    emit_structured_log(logger, event)
    serialized = stream.getvalue().strip()
    parsed = json.loads(serialized)

    assert parsed["module_name"] == "M5 Final Gatekeeping Engine"
    assert parsed["event_type"] == "gate_decision_log"
    assert parsed["payload"]["overall_gate"] == "amber"


def test_runtime_error_payload_with_error_contract_serializes() -> None:
    error = WorkflowRuntimeError(
        module_name="M0 Data Adapter Layer",
        source_tag="LSEG",
        error_code="M0_REQUIRED_SIGNAL_FIELD_MISSING",
        error_message="Live research snapshot is missing required EUR/USD implied vol.",
        blocking=True,
        payload={"field_name": "eurusd_implied_vol_pct"},
    )

    event = build_log_event(
        module_name=error.module_name,
        source_tag=error.source_tag,
        event_type="runtime_error",
        payload={
            **error.payload,
            "blocking": error.blocking,
            "degraded_mode": error.degraded_mode,
            "reason": error.error_message,
            "error_contract": to_serializable(error.error_contract_payload()),
        },
        error_code=error.error_code,
        degraded_mode="blocking",
        error_contract=to_serializable(error.error_contract_payload()),
        timestamp=datetime(2026, 3, 15, 8, 2, tzinfo=timezone.utc),
    )

    parsed = json.loads(event.to_json())
    assert parsed["payload"]["error_contract"]["error_code"] == "M0_REQUIRED_SIGNAL_FIELD_MISSING"
    assert parsed["payload"]["error_contract"]["source"] == "workspace"
    assert parsed["payload"]["error_contract"]["fail_closed"] is True
    assert parsed["payload"]["error_contract"]["contract_version"] == ERROR_CONTRACT_VERSION
    assert parsed["error_contract"]["error_code"] == "M0_REQUIRED_SIGNAL_FIELD_MISSING"
    assert parsed["error_contract"]["stable_error_code"] is True


def test_structured_log_serializes_nested_dates() -> None:
    event = build_log_event(
        module_name="M0 Data Adapter Layer",
        source_tag="IBKR",
        event_type="runtime_error",
        payload={
            "selected_contract": "6EJ6",
            "selected_contract_expiry": date(2026, 4, 13),
        },
        timestamp=datetime(2026, 4, 13, 4, 37, tzinfo=timezone.utc),
    )

    parsed = json.loads(event.to_json())

    assert parsed["payload"]["selected_contract_expiry"] == "2026-04-13"
