from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class WorkflowRuntimeError(Exception):
    module_name: str
    source_tag: str
    error_code: str
    error_message: str
    payload: dict[str, Any] = field(default_factory=dict)
    blocking: bool = True
    degraded_mode: bool = False

    def __str__(self) -> str:
        return self.error_message

    def as_payload(self) -> dict[str, Any]:
        return {
            "error_code": self.error_code,
            "error_message": self.error_message,
            "blocking": self.blocking,
            "degraded_mode": self.degraded_mode,
            "payload": self.payload,
        }
