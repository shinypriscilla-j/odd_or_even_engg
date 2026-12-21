import re
from typing import Final

from src.exceptions.entry_refused_exception import EntryRefusedError
from src.exceptions.errorcodes.errorcodes import ErrorCode
from src.models.odd_even_check_models import CheckResult, Classification

# [0-9] rather than \d so only ASCII digits count as digits.
WHOLE_NUMBER: Final = re.compile(r"(?P<sign>[+-]?)(?P<digits>[0-9]+)")
DECIMAL_NUMBER: Final = re.compile(r"[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+)")
EVEN_LAST_DIGITS: Final = frozenset("02468")
SPACE: Final = " "


def classify(entry: str) -> CheckResult:
    """Apply the entry rules in order (API § 3); the first rule that matches decides."""
    trimmed = entry.strip(SPACE)
    if not trimmed:
        raise EntryRefusedError(ErrorCode.ENTRY_EMPTY)

    whole = WHOLE_NUMBER.fullmatch(trimmed)
    if whole is None:
        raise EntryRefusedError(_refusal_code(trimmed))

    number = _plain_form(whole["sign"], whole["digits"])
    return CheckResult(number=number, classification=_classification(number))


def _refusal_code(trimmed: str) -> ErrorCode:
    if DECIMAL_NUMBER.fullmatch(trimmed):
        return ErrorCode.ENTRY_NOT_WHOLE
    return ErrorCode.ENTRY_NOT_A_NUMBER


def _plain_form(sign: str, digits: str) -> str:
    significant = digits.lstrip("0") or "0"
    if sign == "-" and significant != "0":
        return f"-{significant}"
    return significant


def _classification(number: str) -> Classification:
    # Works on the last digit, never a fixed-size number, so any length is classified (BR-07).
    if number[-1] in EVEN_LAST_DIGITS:
        return Classification.EVEN
    return Classification.ODD
