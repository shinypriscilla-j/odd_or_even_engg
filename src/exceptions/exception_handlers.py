import logging
from datetime import UTC, datetime
from typing import Final, Literal

from fastapi import FastAPI
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from src.exceptions.entry_refused_exception import EntryRefusedError, RequestNotValidError
from src.exceptions.errorcodes.errorcodes import ERROR_DEFINITIONS, ErrorCode
from src.middleware.correlation_id import CORRELATION_ID_HEADER, correlation_id_of
from src.models.odd_even_check_models import Error, ErrorResponse
from src.utility.logger import entry_length, log_event

ENTRY_FIELD: Final[Literal["entry"]] = "entry"


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def error_response(
    code: ErrorCode, correlation_id: str, field: Literal["entry"] | None = None
) -> JSONResponse:
    definition = ERROR_DEFINITIONS[code]
    body = ErrorResponse(
        error=Error(
            code=code,
            message=definition.message,
            field=field,
            correlationId=correlation_id,
            timestamp=utc_now(),
        )
    )
    return JSONResponse(
        body.model_dump(mode="json", exclude_none=True),
        status_code=definition.status,
        headers={CORRELATION_ID_HEADER: correlation_id},
    )


async def handle_entry_refused(request: Request, exc: Exception) -> Response:
    assert isinstance(exc, EntryRefusedError)
    _log_refusal(exc.code)
    return error_response(exc.code, correlation_id_of(request), ENTRY_FIELD)


async def handle_request_not_valid(request: Request, exc: Exception) -> Response:
    assert isinstance(exc, RequestNotValidError)
    _log_refusal(exc.code)
    return error_response(exc.code, correlation_id_of(request))


async def handle_unexpected(request: Request, exc: Exception) -> Response:
    return error_response(ErrorCode.INTERNAL_ERROR, correlation_id_of(request))


def _log_refusal(code: ErrorCode) -> None:
    # Only the entry's length: the raw entry is never logged (API § 8).
    log_event(logging.WARNING, "Request refused", code=code.value, entryLength=entry_length())


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(EntryRefusedError, handle_entry_refused)
    app.add_exception_handler(RequestNotValidError, handle_request_not_valid)
    app.add_exception_handler(Exception, handle_unexpected)
