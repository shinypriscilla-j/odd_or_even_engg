import logging

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.exceptions.errorcodes.errorcodes import ERROR_DEFINITIONS, ErrorCode
from src.middleware.correlation_id import STATE_KEY
from src.utility.logger import log_event, start_request


class RequestLoggingMiddleware:
    """Logs request in, response out and unexpected failures; never a request or response body."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        endpoint = f"{scope['method']} {scope['path']}"
        context = start_request(scope["state"][STATE_KEY], endpoint)
        log_event(logging.INFO, "Request in")

        async def send_capturing_status(message: Message) -> None:
            if message["type"] == "http.response.start":
                context.status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_capturing_status)
        except Exception as exc:
            context.status_code = ERROR_DEFINITIONS[ErrorCode.INTERNAL_ERROR].status
            log_event(
                logging.ERROR,
                "Unexpected failure",
                exc_info=True,
                code=ErrorCode.INTERNAL_ERROR.value,
                exceptionType=type(exc).__name__,
            )
            raise
        finally:
            log_event(logging.INFO, "Response out")
