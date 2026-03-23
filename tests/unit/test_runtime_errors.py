from __future__ import annotations

from datetime import datetime, timezone

from short_eur_system.runtime_errors import (
    ERROR_CONTRACT_VERSION,
    WorkflowRuntimeError,
    is_stable_runtime_error_code,
    stable_runtime_error_codes,
)
from short_eur_system.serialization import to_serializable


def test_workflow_runtime_error_builds_structured_error_contract_companion() -> None:
    error = WorkflowRuntimeError(
        module_name="LsegWorkspaceAdapter",
        source_tag="LSEG",
        error_code="LSEG_IV_RIC_MISSING",
        error_message="Live IV fetch is blocking because EUR/USD implied vol RIC is not configured.",
        blocking=True,
        payload={
            "field_name": "eurusd_implied_vol_pct",
            "configured_ric": None,
            "fetch_mode": "live",
        },
        observed_at=datetime(2026, 3, 17, 7, 0, tzinfo=timezone.utc),
    )

    assert error.error_contract.source == "workspace"
    assert error.error_contract.severity == "fatal"
    assert error.error_contract.error_code == "LSEG_IV_RIC_MISSING"
    assert error.error_contract.field_path == "eurusd_implied_vol_pct"
    assert error.error_contract.fail_closed is True
    assert error.error_contract.retryable is False
    assert error.error_contract.contract_version == ERROR_CONTRACT_VERSION
    assert error.error_contract.stable_error_code is True
    assert error.error_contract.observed_at == datetime(2026, 3, 17, 7, 0, tzinfo=timezone.utc)


def test_workflow_runtime_error_payload_keeps_legacy_fields_and_adds_error_contract() -> None:
    error = WorkflowRuntimeError(
        module_name="M0 Data Adapter Layer",
        source_tag="IBKR",
        error_code="M0_EXECUTION_CONTRACT_STATUS_BLOCKING",
        error_message="Execution contract is not admissible at M0.",
        blocking=True,
        payload={
            "missing_fields": ["days_to_expiry"],
            "selected_contract": "6EH6",
        },
    )

    payload = to_serializable(error.as_payload())

    assert payload["module_name"] == "M0 Data Adapter Layer"
    assert payload["source_tag"] == "IBKR"
    assert payload["error_code"] == "M0_EXECUTION_CONTRACT_STATUS_BLOCKING"
    assert payload["blocking"] is True
    assert payload["payload"]["selected_contract"] == "6EH6"
    assert payload["error_contract"]["source"] == "ibkr"
    assert payload["error_contract"]["field_path"] == "days_to_expiry"
    assert payload["error_contract"]["fail_closed"] is True
    assert payload["error_contract"]["contract_version"] == ERROR_CONTRACT_VERSION
    assert payload["error_contract"]["stable_error_code"] is True


def test_workflow_runtime_error_marks_degraded_errors_without_fail_closed() -> None:
    error = WorkflowRuntimeError(
        module_name="ReplayPayloadLoader",
        source_tag="workspace",
        error_code="WORKSPACE_OPTIONAL_VOL_MISSING",
        error_message="Optional vol field is missing in replay payload.",
        blocking=False,
        degraded_mode=True,
        payload={
            "field_name": "eurusd_realized_vol_pct",
            "reason": "optional field absent",
        },
        retryable=True,
    )

    assert error.error_contract.source == "workspace"
    assert error.error_contract.severity == "degraded"
    assert error.error_contract.fail_closed is False
    assert error.error_contract.retryable is True
    assert error.error_contract.field_path == "eurusd_realized_vol_pct"
    assert error.error_contract.stable_error_code is True


def test_runtime_error_marks_unregistered_error_code_as_not_stable() -> None:
    error = WorkflowRuntimeError(
        module_name="UnitTestRuntime",
        source_tag="derived",
        error_code="CUSTOM_UNREGISTERED_ERROR",
        error_message="Synthetic test error.",
        blocking=False,
    )

    assert error.error_contract.stable_error_code is False
    assert is_stable_runtime_error_code("CUSTOM_UNREGISTERED_ERROR") is False


def test_stable_runtime_error_code_registry_contains_pr1_and_reserved_pr2_pr3_codes() -> None:
    registry = stable_runtime_error_codes()
    assert "M0_REQUIRED_SIGNAL_FIELD_MISSING" in registry
    assert "M0_QUOTE_FALLBACK_POLICY_BLOCKING" in registry
    assert "LSEG_OIS_SOURCE_UNAVAILABLE" in registry
    assert "WORKSPACE_SPOT_MISSING" in registry
    assert "WORKSPACE_SCHEMA_INVALID" in registry
    assert "IBKR_CONTRACT_SELECTION_FAILURE" in registry
    assert "IBKR_EXPIRY_SAME_DAY" in registry
