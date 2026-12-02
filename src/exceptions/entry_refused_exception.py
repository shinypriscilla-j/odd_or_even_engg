from src.exceptions.errorcodes.errorcodes import ErrorCode


class EntryRefusedError(Exception):
    """The entry broke an entry rule; carries the code that names the reason."""

    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code.value)
        self.code = code
