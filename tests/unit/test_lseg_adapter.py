from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest

from short_eur_system.adapters.lseg_workspace import LsegWorkspaceAdapter, LsegWorkspaceConfig
from short_eur_system.runtime_errors import WorkflowRuntimeError


class _FakeLsegData:
    def open_session(self, app_key: str) -> None:
        self.app_key = app_key

    def close_session(self) -> None:
        return None

    def get_data(self, universe, fields):
        return pd.DataFrame(
            [
                {"Instrument": "EUR=", "BID": 1.0819, "ASK": 1.0821, "SEC_YLD_1": None, "SEC_YLD_2": None},
                {"Instrument": "DE2Y", "BID": None, "ASK": None, "SEC_YLD_1": 185.0, "SEC_YLD_2": 185.0},
                {"Instrument": "US2Y", "BID": None, "ASK": None, "SEC_YLD_1": 380.0, "SEC_YLD_2": 380.0},
                {"Instrument": "DE10Y", "BID": None, "ASK": None, "SEC_YLD_1": 220.0, "SEC_YLD_2": 220.0},
                {"Instrument": "US10Y", "BID": None, "ASK": None, "SEC_YLD_1": 395.0, "SEC_YLD_2": 395.0},
            ]
        )

    def get_history(self, ric: str, interval: str, count: int):
        if ric == "EUR=":
            return pd.DataFrame({"MID_PRICE": [1.0900, 1.0850, 1.0820]})
        if ric == "EUR3MO=":
            return pd.DataFrame({"MID_PRICE": [8.6]})
        if ric == "ESTR3MAVG=":
            return pd.DataFrame({"FIXING_1": [1.93565, 1.93571]})
        if ric == "SOFR3MAVG=":
            return pd.DataFrame({"FIXING_1": [3.69099, 3.69077]})
        if ric == "ESTR1YAVG=":
            return pd.DataFrame({"FIXING_1": [2.03653, 2.03519]})
        if ric == ".SR1Y":
            return pd.DataFrame({"FIXING_1": [3.56903, 3.62292]})
        return pd.DataFrame({"MID_PRICE": [1.00, 0.98]})


def test_lseg_adapter_uses_manual_fair_value_input(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    monkeypatch.setattr(lseg_workspace, "ld", _FakeLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            manual_fair_value_estimate=0.95,
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric="ESTR3MAVG=",
            usd_ois_3m_ric="SOFR3MAVG=",
            eur_ois_1y_ric="ESTR1YAVG=",
            usd_ois_1y_ric=".SR1Y",
            eurusd_iv_ric="EUR3MO=",
        )
    )

    snapshot = adapter.fetch_research_snapshot()

    assert snapshot.fair_value_estimate == 0.95
    assert snapshot.eurusd_implied_vol_pct == 8.6
    assert "manual research input" in snapshot.notes[0]
    assert snapshot.fetch_log is not None
    assert snapshot.fetch_log["manual_inputs"]["fair_value_estimate"] == 0.95
    assert datetime.fromisoformat(snapshot.fetch_log["as_of"])


def test_lseg_adapter_can_disable_manual_fair_value_input(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    monkeypatch.setattr(lseg_workspace, "ld", _FakeLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            manual_fair_value_estimate=None,
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric="ESTR3MAVG=",
            usd_ois_3m_ric="SOFR3MAVG=",
            eur_ois_1y_ric="ESTR1YAVG=",
            usd_ois_1y_ric=".SR1Y",
            eurusd_iv_ric="EUR3MO=",
        )
    )

    snapshot = adapter.fetch_research_snapshot()

    assert snapshot.fair_value_estimate is None
    assert snapshot.fetch_log is not None
    assert "manual_inputs" not in snapshot.fetch_log


def test_lseg_adapter_blocks_when_one_ois_ric_is_missing(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    monkeypatch.setattr(lseg_workspace, "ld", _FakeLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric=None,
            usd_ois_3m_ric="SOFR3MAVG=",
            eur_ois_1y_ric="ESTR1YAVG=",
            usd_ois_1y_ric=".SR1Y",
            eurusd_iv_ric="EUR3MO=",
        )
    )

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        adapter.fetch_research_snapshot()

    assert exc_info.value.error_code == "LSEG_OIS_RIC_MISSING"
    assert exc_info.value.blocking is True
    assert exc_info.value.payload["missing_fields"] == ["ecb_ois_3m_change_bp"]
    assert exc_info.value.error_contract.source == "workspace"
    assert exc_info.value.error_contract.field_path == "ecb_ois_3m_change_bp"


def test_lseg_adapter_blocks_when_all_ois_rics_are_missing(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    monkeypatch.setattr(lseg_workspace, "ld", _FakeLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric=None,
            usd_ois_3m_ric=None,
            eur_ois_1y_ric=None,
            usd_ois_1y_ric=None,
            eurusd_iv_ric="EUR3MO=",
        )
    )

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        adapter.fetch_research_snapshot()

    assert exc_info.value.error_code == "LSEG_OIS_RIC_MISSING"
    assert len(exc_info.value.payload["missing_fields"]) == 4


def test_lseg_adapter_blocks_when_iv_ric_is_missing(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    monkeypatch.setattr(lseg_workspace, "ld", _FakeLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric="ESTR3MAVG=",
            usd_ois_3m_ric="SOFR3MAVG=",
            eur_ois_1y_ric="ESTR1YAVG=",
            usd_ois_1y_ric=".SR1Y",
            eurusd_iv_ric=None,
        )
    )

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        adapter.fetch_research_snapshot()

    assert exc_info.value.error_code == "LSEG_IV_RIC_MISSING"
    assert exc_info.value.payload["field_name"] == "eurusd_implied_vol_pct"


def test_lseg_adapter_blocks_when_iv_fetch_fails(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    class _FailingIvLsegData(_FakeLsegData):
        def get_history(self, ric: str, interval: str, count: int):
            if ric == "EUR3MO=":
                raise RuntimeError("iv permission denied")
            return super().get_history(ric, interval, count)

    monkeypatch.setattr(lseg_workspace, "ld", _FailingIvLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric="ESTR3MAVG=",
            usd_ois_3m_ric="SOFR3MAVG=",
            eur_ois_1y_ric="ESTR1YAVG=",
            usd_ois_1y_ric=".SR1Y",
            eurusd_iv_ric="EUR3MO=",
        )
    )

    with pytest.raises(WorkflowRuntimeError) as exc_info:
        adapter.fetch_research_snapshot()

    assert exc_info.value.error_code == "LSEG_IV_FETCH_FAILED"
    assert exc_info.value.blocking is True


def test_lseg_adapter_accepts_dot_prefixed_usd_ois_1y_mapping(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    monkeypatch.setattr(lseg_workspace, "ld", _FakeLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric="ESTR3MAVG=",
            usd_ois_3m_ric="SOFR3MAVG=",
            eur_ois_1y_ric="ESTR1YAVG=",
            usd_ois_1y_ric=".SR1Y",
            eurusd_iv_ric="EUR3MO=",
        )
    )

    snapshot = adapter.fetch_research_snapshot()

    assert snapshot.fed_ois_1y_change_bp == pytest.approx(5.389)


def test_lseg_adapter_reads_fixing_series_for_execution_version_ois_rics(monkeypatch) -> None:
    from short_eur_system.adapters import lseg_workspace

    monkeypatch.setattr(lseg_workspace, "ld", _FakeLsegData())

    adapter = LsegWorkspaceAdapter(
        LsegWorkspaceConfig(
            app_key="demo",
            eu_2y_ric="DE2Y",
            us_2y_ric="US2Y",
            eu_10y_ric="DE10Y",
            us_10y_ric="US10Y",
            eur_ois_3m_ric="ESTR3MAVG=",
            usd_ois_3m_ric="SOFR3MAVG=",
            eur_ois_1y_ric="ESTR1YAVG=",
            usd_ois_1y_ric=".SR1Y",
            eurusd_iv_ric="EUR3MO=",
        )
    )

    snapshot = adapter.fetch_research_snapshot()

    assert snapshot.ecb_ois_3m_change_bp == pytest.approx(0.006)
    assert snapshot.fed_ois_3m_change_bp == pytest.approx(-0.022)
    assert snapshot.ecb_ois_1y_change_bp == pytest.approx(-0.134)
