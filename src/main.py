from fastapi import FastAPI

from src.exceptions.exception_handlers import register_exception_handlers
from src.middleware.correlation_id import CorrelationIdMiddleware
from src.routes.odd_even_check_routes import router


def create_app() -> FastAPI:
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
    app.add_middleware(CorrelationIdMiddleware)
    return app


app = create_app()
