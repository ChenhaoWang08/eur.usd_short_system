from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from short_eur_system import EventOverrideReasonCode, WorkflowConfig
from short_eur_system.__main__ import _load_event_override


def _write_event_override(tmp_path, payload: dict[str, object]) -> str:
    path = tmp_path / "event_override.json"
    path.write_text(json.dumps(payload))
    return str(path)


def test_event_override_loads_valid_structured_object(tmp_path) -> None:
    path = _write_event_override(
        tmp_path,
        {
            "event_override": {
                "enabled": True,
                "event_name": "ECB bridge gap",
                "event_time_utc": "2026-03-16T12:00:00+00:00",
                "hours_to_event": 4.0,
                "event_bias": -0.6,
                "source_type": "manual_bridge",
                "reason_code": "LSEG_CALENDAR_GAP",
                "entered_by": "ops_user",
                "entered_at": "2026-03-16T07:30:00+00:00",
                "expires_at": "2026-03-16T13:00:00+00:00",
            }
        },
    )

    event_override = _load_event_override(
        path,
        config=WorkflowConfig(),
        now=datetime(2026, 3, 16, 8, 0, tzinfo=timezone.utc),
    )

    assert event_override is not None
    assert event_override.reason_code == EventOverrideReasonCode.LSEG_CALENDAR_GAP
    assert event_override.source_type == "manual_bridge"


def test_event_override_disabled_returns_none(tmp_path) -> None:
    path = _write_event_override(
        tmp_path,
        {"event_override": {"enabled": False}},
    )

    assert _load_event_override(path, config=WorkflowConfig()) is None


def test_event_override_rejects_market_data_fields(tmp_path) -> None:
    path = _write_event_override(
        tmp_path,
        {
            "event_override": {
                "enabled": True,
                "event_name": "ECB bridge gap",
                "event_time_utc": "2026-03-16T12:00:00+00:00",
                "hours_to_event": 4.0,
                "event_bias": -0.6,
                "source_type": "manual_bridge",
                "reason_code": "LSEG_CALENDAR_GAP",
                "entered_by": "ops_user",
                "entered_at": "2026-03-16T07:30:00+00:00",
                "expires_at": "2026-03-16T13:00:00+00:00",
                "eurusd_spot": 1.08,
            }
        },
    )

    with pytest.raises(ValueError, match="unsupported fields"):
        _load_event_override(path, config=WorkflowConfig())


def test_event_override_rejects_expired_ttl(tmp_path) -> None:
    path = _write_event_override(
        tmp_path,
        {
            "event_override": {
                "enabled": True,
                "event_name": "ECB bridge gap",
                "event_time_utc": "2026-03-16T12:00:00+00:00",
                "hours_to_event": 4.0,
                "event_bias": -0.6,
                "source_type": "manual_bridge",
                "reason_code": "LSEG_CALENDAR_GAP",
                "entered_by": "ops_user",
                "entered_at": "2026-03-16T07:30:00+00:00",
                "expires_at": "2026-03-16T07:45:00+00:00",
            }
        },
    )

    with pytest.raises(ValueError, match="expired"):
        _load_event_override(
            path,
            config=WorkflowConfig(),
            now=datetime(2026, 3, 16, 8, 0, tzinfo=timezone.utc),
        )
