from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .contracts.common import KNOWN_SYSTEM_ERROR_CODES


ERROR_CONTRACT_VERSION = "error_contract.v1"

# PR-1 foundation:
# - Keep current runtime codes stable.
# - Reserve owner-ratified fatal-rule codes for PR-2/PR-3/PR-4 without changing behavior yet.
_STABLE_RUNTIME_ERROR_CODES = frozenset(
    {
        *KNOWN_SYSTEM_ERROR_CODES,
        "LSEG_IV_FETCH_FAILED",
        "LSEG_IV_REQUIRED_MISSING",
        "LSEG_IV_RIC_MISSING",
        "LSEG_OIS_FETCH_FAILED",
        "LSEG_OIS_RIC_MISSING",
        "LSEG_OIS_SOURCE_UNAVAILABLE",
        "M0_EXECUTION_CONTRACT_STATUS_BLOCKING",
        "M0_QUOTE_FALLBACK_POLICY_BLOCKING",
        "M0_QUOTE_FALLBACK_METADATA_ONLY",
        "M0_REQUIRED_SIGNAL_FIELD_MISSING",
        "WORKSPACE_OPTIONAL_VOL_MISSING",
        # Reserved for PR-2 Workspace fatal-rules cutover.
        "WORKSPACE_SPOT_MISSING",
        "WORKSPACE_OIS_MISSING",
        "WORKSPACE_YIELDS_MISSING",
        "WORKSPACE_SCHEMA_INVALID",
        "WORKSPACE_PROVIDER_INVALID_OBJECT",
        # Reserved for PR-3 IBKR fatal-rules part 1.
        "IBKR_CONTRACT_SELECTION_FAILURE",
        "IBKR_EXPIRY_SAME_DAY",
        "IBKR_EXPIRY_MISSING",
        "IBKR_PROVIDER_SESSION_FAILURE",
        # Reserved for PR-4 M0 abort surfacing.
        "ENGINE_ABORT_AT_M0",
    }
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_error_source(*, module_name: str, source_tag: str) -> str:
    normalized = source_tag.strip().lower()
    if normalized in {"lseg", "workspace"}:
        return "workspace"
    if normalized == "ibkr":
        return "ibkr"
    if module_name.startswith("M0"):
        return "m0_validator"
    return normalized or "engine"


def _infer_field_path(payload: dict[str, Any]) -> str | None:
    explicit_field_path = payload.get("field_path")
    if isinstance(explicit_field_path, str) and explicit_field_path:
        return explicit_field_path

    field_name = payload.get("field_name")
    if isinstance(field_name, str) and field_name:
        return field_name

    missing_fields = payload.get("missing_fields")
    if (
        isinstance(missing_fields, list)
        and len(missing_fields) == 1
        and isinstance(missing_fields[0], str)
        and missing_fields[0]
    ):
        return missing_fields[0]
    return None


def stable_runtime_error_codes() -> tuple[str, ...]:
    return tuple(sorted(_STABLE_RUNTIME_ERROR_CODES))


def is_stable_runtime_error_code(error_code: str) -> bool:
    return error_code in _STABLE_RUNTIME_ERROR_CODES


@dataclass(frozen=True)
class ErrorContract:
    source: str
    severity: str
    error_code: str
    field_path: str | None
    message: str
    provider_detail: dict[str, Any]
    fail_closed: bool
    retryable: bool
    observed_at: datetime
    contract_version: str
    stable_error_code: bool

    def as_payload(self) -> dict[str, Any]:
        return {
            "contract_version": self.contract_version,
            "source": self.source,
            "severity": self.severity,
            "error_code": self.error_code,
            "stable_error_code": self.stable_error_code,
            "field_path": self.field_path,
            "message": self.message,
            "provider_detail": self.provider_detail,
            "fail_closed": self.fail_closed,
            "retryable": self.retryable,
            "observed_at": self.observed_at,
        }


@dataclass(frozen=True)
class WorkflowRuntimeError(Exception):
    module_name: str
    source_tag: str
    error_code: str
    error_message: str
    payload: dict[str, Any] = field(default_factory=dict)
    blocking: bool = True
    degraded_mode: bool = False
    field_path: str | None = None
    provider_detail: dict[str, Any] = field(default_factory=dict)
    retryable: bool = False
    observed_at: datetime = field(default_factory=_utc_now)
    error_contract: ErrorContract = field(init=False)

    def __post_init__(self) -> None:
        provider_detail = self.provider_detail or self.payload
        severity = "fatal" if self.blocking else "degraded" if self.degraded_mode else "info"
        object.__setattr__(
            self,
            "error_contract",
            ErrorContract(
                source=_normalize_error_source(
                    module_name=self.module_name,
                    source_tag=self.source_tag,
                ),
                severity=severity,
                error_code=self.error_code,
                field_path=self.field_path or _infer_field_path(self.payload),
                message=self.error_message,
                provider_detail=provider_detail,
                fail_closed=self.blocking,
                retryable=self.retryable,
                observed_at=self.observed_at,
                contract_version=ERROR_CONTRACT_VERSION,
                stable_error_code=is_stable_runtime_error_code(self.error_code),
            ),
        )

    def __str__(self) -> str:
        return self.error_message

    def error_contract_payload(self) -> dict[str, Any]:
        return self.error_contract.as_payload()

    def as_payload(self) -> dict[str, Any]:
        return {
            "module_name": self.module_name,
            "source_tag": self.source_tag,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "blocking": self.blocking,
            "degraded_mode": self.degraded_mode,
            "payload": self.payload,
            "error_contract": self.error_contract_payload(),
        }
