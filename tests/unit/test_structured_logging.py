from __future__ import annotations

from datetime import datetime, timezone
import io
import json

from short_eur_system.structured_logging import (
    build_log_event,
    configure_structured_logger,
    emit_structured_log,
)


def test_build_log_event_includes_required_fields() -> None:
    event = build_log_event(
        module_name="M2 Thesis State Machine",
        source_tag="unit_test",
        event_type="state_transition_log",
        payload={"previous_state": "monitoring", "new_state": "active_short"},
        thesis_version_id="thesis-001",
        degraded_mode="ssot_pending",
        error_code="E_SAMPLE",
        timestamp=datetime(2026, 3, 15, 8, 0, tzinfo=timezone.utc),
    )

    payload = event.as_dict()
    assert payload["timestamp"] == "2026-03-15T08:00:00+00:00"
    assert payload["module_name"] == "M2 Thesis State Machine"
    assert payload["thesis_version_id"] == "thesis-001"
    assert payload["source_tag"] == "unit_test"
    assert payload["event_type"] == "state_transition_log"
    assert payload["payload"]["new_state"] == "active_short"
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
