from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pytest

from short_eur_system.__main__ import (
    _apply_live_ric_defaults,
    _load_payload,
    _parse_args,
    _resolve_runtime_mode,
)
from short_eur_system.config import WorkflowConfig


def test_replay_payload_marks_snapshots_as_replay() -> None:
    research_snapshot, execution_snapshot = _load_payload(
        Path("examples/sample_payload.json")
    )

    assert research_snapshot.data_mode == "replay"
    assert research_snapshot.source_tag == "LSEG"
    assert research_snapshot.fetch_log is not None
    assert research_snapshot.fetch_log["adapter_name"] == "ReplayPayloadLoader"
    assert research_snapshot.fetch_log["mode"] == "replay"

    assert execution_snapshot.data_mode == "replay"
    assert execution_snapshot.source_tag == "IBKR"
    assert execution_snapshot.fetch_log is not None
    assert execution_snapshot.fetch_log["adapter_name"] == "ReplayPayloadLoader"
    assert execution_snapshot.fetch_log["mode"] == "replay"


def test_cli_defaults_to_live_mode(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["short_eur_system"])

    args = _parse_args()

    assert args.mode == "live"
    assert args.input is None
    assert _resolve_runtime_mode(args) == "live"


def test_replay_mode_requires_input_path() -> None:
    args = argparse.Namespace(mode="replay", live=False, input=None, event_override=None)

    with pytest.raises(SystemExit, match="--mode replay requires --input."):
        _resolve_runtime_mode(args)


def test_live_mode_rejects_replay_payload_path() -> None:
    args = argparse.Namespace(
        mode="live",
        live=False,
        input="examples/sample_payload.json",
        event_override=None,
    )

    with pytest.raises(SystemExit, match="--input is only supported in --mode replay."):
        _resolve_runtime_mode(args)


def test_replay_mode_rejects_event_override() -> None:
    args = argparse.Namespace(
        mode="replay",
        live=False,
        input="examples/sample_payload.json",
        event_override="examples/event_override.json",
    )

    with pytest.raises(SystemExit, match="--event-override is only supported in live mode."):
        _resolve_runtime_mode(args)


def test_live_ric_defaults_backfill_from_config() -> None:
    args = argparse.Namespace(
        ecb_ois_3m_ric=None,
        fed_ois_3m_ric=None,
        ecb_ois_1y_ric=None,
        fed_ois_1y_ric=None,
        eurusd_iv_ric=None,
    )

    _apply_live_ric_defaults(args, WorkflowConfig())

    assert args.ecb_ois_3m_ric == "ESTR3MAVG="
    assert args.fed_ois_3m_ric == "SOFR3MAVG="
    assert args.ecb_ois_1y_ric == "ESTR1YAVG="
    assert args.fed_ois_1y_ric == ".SR1Y"
    assert args.eurusd_iv_ric == "EUR3MO="
