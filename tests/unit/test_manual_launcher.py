from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

from short_eur_system.__main__ import _MANUAL_LOADER_NAME, _load_payload
from short_eur_system.manual_launcher import _parse_args, _validate_args, main


def test_manual_payload_marks_snapshots_as_manual() -> None:
    research_snapshot, execution_snapshot = _load_payload(
        Path("examples/sample_payload.json"),
        loader_name=_MANUAL_LOADER_NAME,
        data_mode="manual",
    )

    assert research_snapshot.data_mode == "manual"
    assert research_snapshot.fetch_log is not None
    assert research_snapshot.fetch_log["adapter_name"] == _MANUAL_LOADER_NAME
    assert research_snapshot.fetch_log["mode"] == "manual"

    assert execution_snapshot.data_mode == "manual"
    assert execution_snapshot.fetch_log is not None
    assert execution_snapshot.fetch_log["adapter_name"] == _MANUAL_LOADER_NAME
    assert execution_snapshot.fetch_log["mode"] == "manual"


def test_manual_launcher_defaults_to_sample_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["short_eur_system.manual_launcher"])

    args = _parse_args()

    assert args.input == "examples/sample_payload.json"
    assert args.feishu_run_type == "manual_run"


def test_manual_launcher_rejects_ticket_action_without_gate_action() -> None:
    args = _parse_args_for_validation(ticket_action="approve")

    with pytest.raises(SystemExit, match="--ticket-action requires --gate-action."):
        _validate_args(args)


def test_manual_launcher_emits_manual_mode_output(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "short_eur_system.manual_launcher",
            "--input",
            "examples/sample_payload.json",
        ],
    )

    main()

    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "waiting_gate_approval"
    assert payload["market_context"]["research_snapshot"]["data_mode"] == "manual"
    assert payload["market_context"]["execution_snapshot"]["data_mode"] == "manual"


def _parse_args_for_validation(**overrides: str | None) -> object:
    argv = ["short_eur_system.manual_launcher"]
    for key, value in overrides.items():
        if value is None:
            continue
        argv.extend([f"--{key.replace('_', '-')}", value])
    original_argv = sys.argv
    try:
        sys.argv = argv
        return _parse_args()
    finally:
        sys.argv = original_argv
