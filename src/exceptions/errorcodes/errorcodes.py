from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class ErrorCode(StrEnum):
    REQUEST_NOT_VALID = "OEC-4000"
    ENTRY_EMPTY = "OEC-4001"
    ENTRY_NOT_A_NUMBER = "OEC-4002"
    ENTRY_NOT_WHOLE = "OEC-4003"
    INTERNAL_ERROR = "OEC-5000"


@dataclass(frozen=True)
class ErrorDefinition:
    status: int
    message: str


ERROR_DEFINITIONS: Final[dict[ErrorCode, ErrorDefinition]] = {
    ErrorCode.REQUEST_NOT_VALID: ErrorDefinition(400, "The request is not valid"),
    ErrorCode.ENTRY_EMPTY: ErrorDefinition(400, "Please enter a number"),
    ErrorCode.ENTRY_NOT_A_NUMBER: ErrorDefinition(400, "Please enter a valid number"),
    ErrorCode.ENTRY_NOT_WHOLE: ErrorDefinition(400, "Please enter a whole number"),
    ErrorCode.INTERNAL_ERROR: ErrorDefinition(500, "Internal server error"),
}
