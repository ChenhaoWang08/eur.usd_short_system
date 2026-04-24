from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from short_eur_system.adapters.ibkr_tws import IBKRTwsAdapter, IBKRTwsConfig


class _FakeContractApp:
    def __init__(self, details: list[object]) -> None:
        self.details = details
        self.contract_detail_events = {}
        self.contract_details_map = {}

    def next_request_id(self) -> int:
        return 1000

    def reqContractDetails(self, request_id: int, query: object) -> None:
        self.contract_details_map[request_id] = self.details
        self.contract_detail_events[request_id].set()


def _contract_detail(local_symbol: str, expiry: datetime) -> object:
    return SimpleNamespace(
        contract=SimpleNamespace(
            localSymbol=local_symbol,
            symbol="EUR",
            lastTradeDateOrContractMonth=expiry.strftime("%Y%m%d"),
        )
    )


def test_auto_contract_selection_skips_same_day_expiry() -> None:
    today = datetime.now(timezone.utc)
    same_day = _contract_detail("6E_SAME_DAY", today)
    next_contract = _contract_detail("6E_NEXT", today + timedelta(days=35))
    later_contract = _contract_detail("6E_LATER", today + timedelta(days=70))
    app = _FakeContractApp([later_contract, same_day, next_contract])

    selected = IBKRTwsAdapter(IBKRTwsConfig())._resolve_contract_details(app)

    assert selected.selected is next_contract
    assert selected.selection_mode == "expiry_ascending_first_after_today"
