import io
import json
import re
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.main import create_app
from src.settings.settings import Settings
from src.utility.logger import configure_logging

PATH = "/odd-even-checks"
ENDPOINT = "POST /odd-even-checks"
HEADER = "X-Correlation-ID"
SENT_ID = "3f2b6c1e-9a4d-4e2b-8c71-1d2e3f4a5b6c"
SETTINGS = Settings(service="odd-even-check-service", environment="dev", log_level="INFO")
MANDATORY_FIELDS = {
    "timestamp",
    "level",
    "correlationId",
    "service",
    "environment",
    "endpoint",
    "statusCode",
    "durationMs",
    "message",
}
ISO_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")


@pytest.fixture(autouse=True)
def fake_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.utility.logger.clock", lambda: 1.0)


@pytest.fixture
def stream() -> io.StringIO:
    return io.StringIO()


@pytest.fixture
def client(stream: io.StringIO) -> Iterator[TestClient]:
    app = create_app()
    configure_logging(SETTINGS, stream)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def _lines(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def _line(stream: io.StringIO, message: str) -> dict[str, Any]:
    matches = [line for line in _lines(stream) if line["message"] == message]
    assert len(matches) == 1, f"expected one {message!r} line, got {matches}"
    return matches[0]


def _post(client: TestClient, content: str) -> None:
    client.post(PATH, content=content, headers={HEADER: SENT_ID})


class TestB04MandatoryFields:
    def test_every_line_has_the_mandatory_fields(
        self, client: TestClient, stream: io.StringIO
    ) -> None:
        _post(client, '{"entry": "13579"}')

        lines = _lines(stream)
        assert lines
        for line in lines:
            assert line.keys() >= MANDATORY_FIELDS
            assert ISO_UTC.fullmatch(line["timestamp"])
            assert line["correlationId"] == SENT_ID
            assert line["service"] == "odd-even-check-service"
            assert line["environment"] == "dev"
            assert line["endpoint"] == ENDPOINT
            assert line["durationMs"] == 0


class TestB04LogPoints:
    def test_request_in_is_info(self, client: TestClient, stream: io.StringIO) -> None:
        _post(client, '{"entry": "13579"}')

        line = _line(stream, "Request in")
        assert line["level"] == "INFO"
        assert line["statusCode"] is None

    def test_check_completed_is_info_with_classification(
        self, client: TestClient, stream: io.StringIO
    ) -> None:
        _post(client, '{"entry": "13579"}')

        line = _line(stream, "Check completed")
        assert line["level"] == "INFO"
        assert line["classification"] == "ODD"

    def test_response_out_is_info_with_status(
        self, client: TestClient, stream: io.StringIO
    ) -> None:
        _post(client, '{"entry": "13579"}')

        line = _line(stream, "Response out")
        assert line["level"] == "INFO"
        assert line["statusCode"] == 200

    @pytest.mark.parametrize(
        ("content", "code", "entry_length"),
        [
            ("not json", "OEC-4000", None),
            ('{"entry": 7}', "OEC-4000", None),
            ("{}", "OEC-4001", None),
            ('{"entry": "   "}', "OEC-4001", 3),
            ('{"entry": "abc"}', "OEC-4002", 3),
            ('{"entry": "4.5"}', "OEC-4003", 3),
        ],
    )
    def test_refusal_is_warn_with_code_and_entry_length(
        self,
        client: TestClient,
        stream: io.StringIO,
        content: str,
        code: str,
        entry_length: int | None,
    ) -> None:
        _post(client, content)

        line = _line(stream, "Request refused")
        assert line["level"] == "WARN"
        assert line["code"] == code
        assert line["entryLength"] == entry_length
        assert _line(stream, "Response out")["statusCode"] == 400

    def test_unexpected_failure_is_error_with_type_and_stack_trace(
        self, client: TestClient, stream: io.StringIO, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken_classify(entry: str) -> None:
            raise RuntimeError("classifier failed")

        monkeypatch.setattr("src.routes.odd_even_check_routes.classify", broken_classify)

        _post(client, '{"entry": "7"}')

        line = _line(stream, "Unexpected failure")
        assert line["level"] == "ERROR"
        assert line["code"] == "OEC-5000"
        assert line["exceptionType"] == "RuntimeError"
        assert line["statusCode"] == 500
        assert "Traceback" in line["stackTrace"]
        assert _line(stream, "Response out")["statusCode"] == 500


class TestB04NothingForbidden:
    @pytest.mark.parametrize("entry", ["13579", "abc"])
    def test_raw_entry_is_never_logged(
        self, client: TestClient, stream: io.StringIO, entry: str
    ) -> None:
        _post(client, json.dumps({"entry": entry}))

        assert stream.getvalue()
        assert entry not in stream.getvalue()

    def test_refusal_line_holds_entry_length(self, client: TestClient, stream: io.StringIO) -> None:
        _post(client, '{"entry": "abc"}')

        assert _line(stream, "Request refused")["entryLength"] == 3
