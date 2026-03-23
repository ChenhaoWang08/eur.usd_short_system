from __future__ import annotations

import sys

import pytest

from short_eur_system.__main__ import _parse_args


def test_cli_no_longer_exposes_event_override_argument(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["short_eur_system"])
    args = _parse_args()

    assert not hasattr(args, "event_override")


def test_cli_rejects_removed_event_override_flag(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["short_eur_system", "--event-override", "legacy.json"])

    with pytest.raises(SystemExit):
        _parse_args()
