from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.main import create_app

PATH = "/odd-even-checks"
HEADER = "X-Correlation-ID"
SENT_ID = "3f2b6c1e-9a4d-4e2b-8c71-1d2e3f4a5b6c"
GENERATED_ID = "generated-correlation-id"
FIXED_NOW = datetime(2026, 12, 2, 10, 15, 30, tzinfo=UTC)
TIMESTAMP = "2026-12-02T10:15:30Z"


@pytest.fixture(autouse=True)
def fake_clock_and_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.exceptions.exception_handlers.utc_now", lambda: FIXED_NOW)
    monkeypatch.setattr("src.middleware.correlation_id.new_correlation_id", lambda: GENERATED_ID)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(), raise_server_exceptions=False) as test_client:
        yield test_client


def _error(code: str, message: str, field: str | None, correlation_id: str) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if field is not None:
        error["field"] = field
    error["correlationId"] = correlation_id
    error["timestamp"] = TIMESTAMP
    return {"error": error}


class TestB03WholeNumber:
    @pytest.mark.parametrize("entry", ["7", "+007"])
    def test_whole_number_returns_number_and_classification(
        self, client: TestClient, entry: str
    ) -> None:
        response = client.post(PATH, json={"entry": entry}, headers={HEADER: SENT_ID})

        assert response.status_code == 200
        assert response.json() == {"number": "7", "classification": "ODD"}
        assert response.headers[HEADER] == SENT_ID


class TestB03EntryRefused:
    @pytest.mark.parametrize(
        ("entry", "code", "message"),
        [
            ("", "OEC-4001", "Please enter a number"),
            ("abc", "OEC-4002", "Please enter a valid number"),
            ("4.5", "OEC-4003", "Please enter a whole number"),
        ],
    )
    def test_refused_entry_returns_its_error(
        self, client: TestClient, entry: str, code: str, message: str
    ) -> None:
        response = client.post(PATH, json={"entry": entry}, headers={HEADER: SENT_ID})

        assert response.status_code == 400
        assert response.json() == _error(code, message, "entry", SENT_ID)
        assert response.headers[HEADER] == SENT_ID

    @pytest.mark.parametrize("body", ["{}", '{"entry": null}'])
    def test_missing_or_null_entry_returns_oec_4001(self, client: TestClient, body: str) -> None:
        response = client.post(PATH, content=body, headers={HEADER: SENT_ID})

        assert response.status_code == 400
        assert response.json() == _error("OEC-4001", "Please enter a number", "entry", SENT_ID)


class TestB03RequestNotValid:
    @pytest.mark.parametrize(
        "body",
        [
            "not json",
            '{"entry": 7}',
            # Approved gap decision: extra properties and non-object JSON are not a valid request.
            '{"entry": "7", "extra": 1}',
            "[]",
            '"7"',
        ],
    )
    def test_request_not_valid_returns_oec_4000_without_field(
        self, client: TestClient, body: str
    ) -> None:
        response = client.post(PATH, content=body, headers={HEADER: SENT_ID})

        assert response.status_code == 400
        assert response.json() == _error("OEC-4000", "The request is not valid", None, SENT_ID)
        assert response.headers[HEADER] == SENT_ID


class TestB03UnexpectedFailure:
    def test_classifier_failure_returns_oec_5000_without_field(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken_classify(entry: str) -> None:
            raise RuntimeError("classifier failed")

        monkeypatch.setattr("src.routes.odd_even_check_routes.classify", broken_classify)

        response = client.post(PATH, json={"entry": "7"}, headers={HEADER: SENT_ID})

        assert response.status_code == 500
        assert response.json() == _error("OEC-5000", "Internal server error", None, SENT_ID)
        assert response.headers[HEADER] == SENT_ID


class TestB03CorrelationId:
    def test_sent_id_is_returned_in_header_and_error(self, client: TestClient) -> None:
        response = client.post(PATH, json={"entry": "abc"}, headers={HEADER: SENT_ID})

        assert response.headers[HEADER] == SENT_ID
        assert response.json()["error"]["correlationId"] == SENT_ID

    def test_absent_id_is_generated_in_header_and_error(self, client: TestClient) -> None:
        response = client.post(PATH, json={"entry": "abc"})

        assert response.headers[HEADER] == GENERATED_ID
        assert response.json()["error"]["correlationId"] == GENERATED_ID

    def test_absent_id_is_generated_on_success(self, client: TestClient) -> None:
        response = client.post(PATH, json={"entry": "7"})

        assert response.headers[HEADER] == GENERATED_ID


class TestB03Repeatable:
    def test_same_entry_twice_returns_same_response(self, client: TestClient) -> None:
        first = client.post(PATH, json={"entry": "8"}, headers={HEADER: SENT_ID})
        second = client.post(PATH, json={"entry": "8"}, headers={HEADER: SENT_ID})

        assert first.status_code == second.status_code == 200
        assert first.json() == second.json() == {"number": "8", "classification": "EVEN"}
