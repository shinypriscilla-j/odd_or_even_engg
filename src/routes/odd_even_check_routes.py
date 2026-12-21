import json
import logging
from typing import Any, Final

from fastapi import APIRouter
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.exceptions.entry_refused_exception import EntryRefusedError, RequestNotValidError
from src.exceptions.errorcodes.errorcodes import ErrorCode
from src.models.odd_even_check_models import CheckRequest
from src.services.odd_even_classifier import classify
from src.utility.logger import log_event, record_entry_length

ENTRY_KEY: Final = "entry"

router = APIRouter()


@router.post("/odd-even-checks")
async def check_odd_or_even(request: Request) -> JSONResponse:
    entry = _entry_from(await request.body())
    record_entry_length(len(entry))
    result = classify(entry)
    log_event(logging.INFO, "Check completed", classification=result.classification.value)
    return JSONResponse(result.model_dump(mode="json"))


def _entry_from(raw_body: bytes) -> str:
    """Parses the body by hand so the framework's own validation errors never reach the caller."""
    body = _parse_json(raw_body)
    if not isinstance(body, dict) or set(body) - {ENTRY_KEY}:
        raise RequestNotValidError()
    if body.get(ENTRY_KEY) is None:
        raise EntryRefusedError(ErrorCode.ENTRY_EMPTY)
    if not isinstance(body[ENTRY_KEY], str):
        raise RequestNotValidError()
    return CheckRequest.model_validate(body).entry


def _parse_json(raw_body: bytes) -> Any:
    try:
        return json.loads(raw_body)
    except ValueError as exc:
        raise RequestNotValidError() from exc
