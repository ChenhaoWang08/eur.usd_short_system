from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import logging
from typing import Any, TextIO

from .serialization import to_serializable


@dataclass(frozen=True)
class StructuredLogEvent:
    timestamp: datetime
    module_name: str
    regime_version_id: str | None
    episode_version_id: str | None
    source_tag: str
    event_type: str
    payload: dict[str, Any]
    error_code: str | None = None
    degraded_mode: str | None = None
    error_contract: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        record = to_serializable(asdict(self))
        record["timestamp"] = self.timestamp.isoformat()
        return record

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), sort_keys=True)


def build_log_event(
    module_name: str,
    source_tag: str,
    event_type: str,
    payload: dict[str, Any],
    *,
    regime_version_id: str | None = None,
    episode_version_id: str | None = None,
    error_code: str | None = None,
    degraded_mode: str | None = None,
    error_contract: dict[str, Any] | None = None,
    timestamp: datetime | None = None,
) -> StructuredLogEvent:
    return StructuredLogEvent(
        timestamp=timestamp or datetime.now(timezone.utc),
        module_name=module_name,
        regime_version_id=regime_version_id,
        episode_version_id=episode_version_id,
        source_tag=source_tag,
        event_type=event_type,
        payload=payload,
        error_code=error_code,
        degraded_mode=degraded_mode,
        error_contract=error_contract,
    )


def configure_structured_logger(
    name: str = "short_eur_system",
    *,
    level: int = logging.INFO,
    stream: TextIO | None = None,
    reset_handlers: bool = True,
) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    if reset_handlers:
        logger.handlers.clear()

    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    return logger


def emit_structured_log(
    logger: logging.Logger,
    event: StructuredLogEvent,
    *,
    level: int = logging.INFO,
) -> None:
    logger.log(level, event.to_json())
