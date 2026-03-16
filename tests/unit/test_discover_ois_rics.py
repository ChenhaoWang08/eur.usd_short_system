from __future__ import annotations

import pandas as pd

from short_eur_system.tools import discover_ois_rics


class _FakeDiscovery:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def search(self, query: str, top: int):
        self.calls.append(query)
        if query == "EUR 3M ESTR OIS":
            return pd.DataFrame()
        return pd.DataFrame(
            [
                {
                    "DocumentTitle": f"{query} venue candidate",
                    "RIC": "TEST_RIC=ICAP",
                    "Tenor": "3M",
                    "Currency": "EUR",
                    "QuoteAvailability": True,
                },
                {
                    "DocumentTitle": f"{query} REFINITIV candidate",
                    "RIC": "TEST_RIC=",
                    "Tenor": "3M",
                    "Currency": "EUR",
                    "QuoteAvailability": True,
                },
            ]
        )


class _FakeLsegClient:
    def __init__(self) -> None:
        self.discovery = _FakeDiscovery()

    def open_session(self, app_key: str) -> None:
        self.app_key = app_key

    def close_session(self) -> None:
        return None

    def get_data(self, universe, fields):
        return pd.DataFrame([{"Instrument": universe[0], "BID": 1.0}])


def test_discovery_returns_candidates_when_sdk_search_is_available() -> None:
    fake_client = _FakeLsegClient()
    result = discover_ois_rics.discover_ois_candidates(app_key="demo", ld_client=fake_client)

    assert result["status"] == "ok"
    assert result["queries"][0]["discovery_status"] == "ok"
    assert fake_client.discovery.calls[:2] == ["EUR 3M ESTR OIS", "ESTR 3M OIS"]
    assert result["queries"][0]["preferred_ric"] == "TEST_RIC="
    assert result["queries"][0]["candidates"][0]["ric"] == "TEST_RIC="
    assert result["queries"][0]["candidates"][0]["matched_query"] == "ESTR 3M OIS"


def test_discovery_returns_empty_but_valid_when_sdk_is_missing(monkeypatch) -> None:
    monkeypatch.setattr(discover_ois_rics, "ld", None)
    result = discover_ois_rics.discover_ois_candidates(app_key="demo")

    assert result["status"] == "unavailable"
    assert result["error_code"] == "LSEG_OIS_SOURCE_UNAVAILABLE"
    assert result["queries"][0]["candidates"] == []
