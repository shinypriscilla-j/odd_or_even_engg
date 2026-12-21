import uuid
from typing import Final

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CORRELATION_ID_HEADER: Final = "X-Correlation-ID"
STATE_KEY: Final = "correlation_id"


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def correlation_id_of(request: Request) -> str:
    correlation_id: str = request.state.correlation_id
    return correlation_id


class CorrelationIdMiddleware:
    """Uses the caller's X-Correlation-ID, or generates one, and returns it on every response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        correlation_id = Headers(scope=scope).get(CORRELATION_ID_HEADER)
        if correlation_id is None:
            correlation_id = new_correlation_id()
        # Kept in the shared request state so the 500 handler, which runs outside this
        # middleware, can still read it.
        scope.setdefault("state", {})[STATE_KEY] = correlation_id

        async def send_with_correlation_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)[CORRELATION_ID_HEADER] = correlation_id
            await send(message)

        await self.app(scope, receive, send_with_correlation_id)
