from src.exceptions.errorcodes.errorcodes import ErrorCode


class EntryRefusedError(Exception):
    """The entry broke an entry rule; carries the code that names the reason."""

    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code.value)
        self.code = code


class RequestNotValidError(Exception):
    """The request failed to parse before the entry rules could run (OEC-4000)."""

    code = ErrorCode.REQUEST_NOT_VALID
