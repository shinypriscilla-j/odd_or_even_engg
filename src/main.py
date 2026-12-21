from fastapi import FastAPI

from src.exceptions.exception_handlers import register_exception_handlers
from src.middleware.correlation_id import CorrelationIdMiddleware
from src.middleware.request_logging import RequestLoggingMiddleware
from src.routes.odd_even_check_routes import router
from src.settings.settings import load_settings
from src.utility.logger import configure_logging


def create_app() -> FastAPI:
    configure_logging(load_settings())
    # The generated docs endpoints are off: the contract names only POST /odd-even-checks.
    app = FastAPI(
        title="Odd or Even Check API",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(router)
    register_exception_handlers(app)
    # Added last runs first: the correlation ID is set before request logging reads it.
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(CorrelationIdMiddleware)
    return app


app = create_app()
