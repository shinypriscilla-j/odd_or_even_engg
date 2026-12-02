from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from src.exceptions.errorcodes.errorcodes import ErrorCode

PLAIN_NUMBER_PATTERN = r"^(0|-?[1-9][0-9]*)$"


class Classification(StrEnum):
    EVEN = "EVEN"
    ODD = "ODD"


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    entry: str


class CheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Text, never a fixed-size number, so no digits are lost (BR-07).
    number: Annotated[str, Field(pattern=PLAIN_NUMBER_PATTERN)]
    classification: Classification


class Error(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_by_name=True, serialize_by_alias=True)

    code: ErrorCode
    message: str
    field: Literal["entry"] | None = None
    correlation_id: str = Field(alias="correlationId")
    timestamp: AwareDatetime


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: Error
