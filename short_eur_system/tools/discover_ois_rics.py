from __future__ import annotations

import json
import os
from typing import Any

try:
    import lseg.data as ld
except ImportError:  # pragma: no cover - depends on local SDK install.
    ld = None


_QUERY_SPECS = (
    {
        "field_name": "ecb_ois_3m_change_bp",
        "label": "ECB 3M OIS",
        "query": "EUR 3M ESTR OIS",
        "queries": (
            "EUR 3M ESTR OIS",
            "ESTR 3M OIS",
            "EUR OIS 3M ESTR",
            "EUR 3M OIS ECB",
        ),
        "tenor": "3M",
        "currency": "EUR",
    },
    {
        "field_name": "fed_ois_3m_change_bp",
        "label": "Fed 3M OIS",
        "query": "USD 3M SOFR OIS",
        "queries": (
            "USD 3M SOFR OIS",
            "SOFR 3M OIS",
            "USD overnight index swap 3M SOFR",
            "USD 3M overnight index swap",
            "USD 3M OIS SOFR Fed",
        ),
        "tenor": "3M",
        "currency": "USD",
    },
    {
        "field_name": "ecb_ois_1y_change_bp",
        "label": "ECB 1Y OIS",
        "query": "EUR 1Y ESTR OIS",
        "queries": (
            "EUR 1Y ESTR OIS",
            "ESTR 1Y OIS",
            "Euro 1Y overnight index swap ESTR",
            "EUR OIS 12M ESTR",
            "EUR 1Y OIS ECB",
        ),
        "tenor": "1Y",
        "currency": "EUR",
    },
    {
        "field_name": "fed_ois_1y_change_bp",
        "label": "Fed 1Y OIS",
        "query": "USD 1Y SOFR OIS",
        "queries": (
            "USD 1Y SOFR OIS",
            "SOFR 1Y OIS",
            "USD overnight index swap 1Y SOFR",
            "USD 12M overnight index swap",
            "USD 1Y OIS SOFR Fed",
        ),
        "tenor": "1Y",
        "currency": "USD",
    },
)


def _normalize_records(result: Any) -> list[dict[str, Any]]:
    if result is None:
        return []
    if hasattr(result, "to_dict"):
        try:
            return list(result.to_dict("records"))
        except TypeError:
            pass
    if isinstance(result, list):
        return [item for item in result if isinstance(item, dict)]
    if isinstance(result, dict):
        if "data" in result and isinstance(result["data"], list):
            return [item for item in result["data"] if isinstance(item, dict)]
        return [result]
    return []


def _candidate_value(record: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in record and record[key] not in (None, ""):
            return record[key]
    return None


def _probe_access(ld_client: Any, ric: str | None) -> bool | None:
    if not ric:
        return None
    try:
        snapshot = ld_client.get_data([ric], ["BID"])
    except Exception:
        return False
    if hasattr(snapshot, "empty"):
        return not snapshot.empty
    return snapshot is not None


def _candidate_rank(candidate: dict[str, Any]) -> tuple[int, int, int, int]:
    ric = str(candidate.get("ric") or "")
    instrument_name = str(candidate.get("instrument_name") or "").upper()
    account_access = candidate.get("account_access")
    return (
        0 if account_access is True else 1 if account_access is None else 2,
        0 if ric.endswith("=") else 1,
        0 if "REFINITIV" in instrument_name else 1,
        len(ric),
    )


def _discover_with_sdk(ld_client: Any, query: str, limit: int) -> list[dict[str, Any]]:
    discovery = getattr(ld_client, "discovery", None)
    search_fn = getattr(discovery, "search", None) if discovery is not None else None
    if search_fn is None:
        return []
    return _normalize_records(search_fn(query=query, top=limit))


def _discover_candidates_for_spec(
    ld_client: Any,
    spec: dict[str, Any],
    limit: int,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    seen_rics: set[str] = set()
    for query in spec["queries"]:
        records = _discover_with_sdk(ld_client, query, limit)
        for record in records:
            ric = _candidate_value(record, "RIC", "Identifier", "Instrument")
            if not ric or ric in seen_rics:
                continue
            seen_rics.add(str(ric))
            candidates.append(
                {
                    "instrument_name": _candidate_value(
                        record,
                        "DocumentTitle",
                        "CommonName",
                        "DisplayName",
                        "Name",
                        "Instrument",
                    ),
                    "ric": ric,
                    "tenor": _candidate_value(record, "Tenor", "tenor") or spec["tenor"],
                    "currency": _candidate_value(record, "Currency", "currency") or spec["currency"],
                    "quote_availability": _candidate_value(
                        record,
                        "QuoteAvailability",
                        "HasQuotes",
                        "hasQuotes",
                    ),
                    "matched_query": query,
                    "account_access": _probe_access(ld_client, ric),
                }
            )
    return sorted(candidates, key=_candidate_rank)


def discover_ois_candidates(
    *,
    app_key: str | None = None,
    limit: int = 10,
    ld_client: Any | None = None,
) -> dict[str, Any]:
    resolved_ld = ld_client if ld_client is not None else ld
    resolved_app_key = app_key or os.getenv("LSEG_APP_KEY")

    result = {
        "status": "ok",
        "source_tag": "LSEG",
        "fetch_mode": "live_discovery",
        "queries": [],
        "error_code": None,
        "reason": None,
    }
    for spec in _QUERY_SPECS:
        result["queries"].append(
            {
                **spec,
                "queries_attempted": list(spec["queries"]),
                "candidates": [],
            }
        )

    if resolved_ld is None:
        result["status"] = "unavailable"
        result["error_code"] = "LSEG_OIS_SOURCE_UNAVAILABLE"
        result["reason"] = "lseg.data SDK is not installed"
        return result
    if not resolved_app_key:
        result["status"] = "unavailable"
        result["error_code"] = "LSEG_OIS_SOURCE_UNAVAILABLE"
        result["reason"] = "LSEG_APP_KEY is not configured"
        return result

    resolved_ld.open_session(app_key=resolved_app_key)
    try:
        for item in result["queries"]:
            candidates = _discover_candidates_for_spec(resolved_ld, item, limit)
            if not candidates:
                item["discovery_status"] = "empty"
                item["discovery_error_code"] = "LSEG_OIS_RIC_UNRESOLVED"
                continue
            item["candidates"] = candidates
            item["preferred_ric"] = candidates[0]["ric"]
            item["discovery_status"] = "ok"
    finally:
        resolved_ld.close_session()
    return result


def main() -> None:
    print(json.dumps(discover_ois_candidates(), indent=2))


if __name__ == "__main__":
    main()
