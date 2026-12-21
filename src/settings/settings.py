import os
from dataclasses import dataclass
from typing import Final

DEFAULT_SERVICE_NAME: Final = "odd-even-check-service"
DEFAULT_ENVIRONMENT: Final = "dev"
DEFAULT_LOG_LEVEL: Final = "INFO"


@dataclass(frozen=True)
class Settings:
    service: str
    environment: str
    log_level: str


def load_settings() -> Settings:
    return Settings(
        service=os.environ.get("SERVICE_NAME", DEFAULT_SERVICE_NAME),
        environment=os.environ.get("ENVIRONMENT", DEFAULT_ENVIRONMENT),
        log_level=os.environ.get("LOG_LEVEL", DEFAULT_LOG_LEVEL),
    )
