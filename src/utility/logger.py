import json
import logging
import sys
import time
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final, TextIO

from src.settings.settings import Settings

LOGGER_NAME: Final = "odd_even_check"
# The design names the warning level WARN.
LEVEL_NAMES: Final = {"WARNING": "WARN"}

clock: Callable[[], float] = time.perf_counter


@dataclass
class RequestContext:
    correlation_id: str
    endpoint: str
    started: float
    status_code: int | None = None
    entry_length: int | None = None


_request_context: ContextVar[RequestContext | None] = ContextVar("request_context", default=None)
_logger = logging.getLogger(LOGGER_NAME)


class JsonFormatter(logging.Formatter):
    """One JSON object per line, mandatory fields first (API § 8)."""

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings

    def format(self, record: logging.LogRecord) -> str:
        fields: dict[str, Any] = getattr(record, "fields", {})
        entry: dict[str, Any] = {
            "timestamp": _iso_utc(record.created),
            "level": LEVEL_NAMES.get(record.levelname, record.levelname),
            "correlationId": fields.pop("correlationId", None),
            "service": self.settings.service,
            "environment": self.settings.environment,
            "endpoint": fields.pop("endpoint", None),
            "statusCode": fields.pop("statusCode", None),
            "durationMs": fields.pop("durationMs", None),
            "message": record.getMessage(),
            **fields,
        }
        if record.exc_info:
            entry["stackTrace"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def configure_logging(settings: Settings, stream: TextIO | None = None) -> None:
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(JsonFormatter(settings))
    _logger.handlers = [handler]
    _logger.setLevel(settings.log_level)
    _logger.propagate = False


def start_request(correlation_id: str, endpoint: str) -> RequestContext:
    context = RequestContext(correlation_id=correlation_id, endpoint=endpoint, started=clock())
    _request_context.set(context)
    return context


def record_entry_length(length: int) -> None:
    context = _request_context.get()
    if context is not None:
        context.entry_length = length


def entry_length() -> int | None:
    context = _request_context.get()
    return context.entry_length if context is not None else None


def log_event(level: int, message: str, *, exc_info: bool = False, **fields: Any) -> None:
    _logger.log(level, message, exc_info=exc_info, extra={"fields": _context_fields() | fields})


def _context_fields() -> dict[str, Any]:
    context = _request_context.get()
    if context is None:
        return {}
    return {
        "correlationId": context.correlation_id,
        "endpoint": context.endpoint,
        "statusCode": context.status_code,
        "durationMs": round((clock() - context.started) * 1000),
    }


def _iso_utc(created: float) -> str:
    moment = datetime.fromtimestamp(created, UTC)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")
