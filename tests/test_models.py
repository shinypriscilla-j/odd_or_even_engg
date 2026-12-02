from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from src.models.odd_even_check_models import CheckRequest, CheckResult, ErrorResponse

OPENAPI_PATH = Path(__file__).resolve().parents[1] / "specs" / "contracts" / "openapi.yaml"
LARGE_NUMBER = "123456789012345678901234567890"


def _contract() -> dict[str, Any]:
    with OPENAPI_PATH.open(encoding="utf-8") as handle:
        loaded: dict[str, Any] = yaml.safe_load(handle)
    return loaded


def _operation() -> dict[str, Any]:
    operation: dict[str, Any] = _contract()["paths"]["/odd-even-checks"]["post"]
    return operation


def _examples(content: dict[str, Any]) -> list[Any]:
    return [example["value"] for example in content["application/json"]["examples"].values()]


def _schema_example(name: str) -> Any:
    return _contract()["components"]["schemas"][name]["example"]


def _request_examples() -> list[Any]:
    return [*_examples(_operation()["requestBody"]["content"]), _schema_example("CheckRequest")]


def _result_examples() -> list[Any]:
    return [*_examples(_operation()["responses"]["200"]["content"]), _schema_example("CheckResult")]


def _error_examples() -> list[Any]:
    responses = _operation()["responses"]
    return [
        *_examples(responses["400"]["content"]),
        *_examples(responses["500"]["content"]),
        _schema_example("ErrorResponse"),
        {"error": _schema_example("Error")},
    ]


class TestB01Types:
    @pytest.mark.parametrize("example", _request_examples())
    def test_every_request_example_is_accepted(self, example: Any) -> None:
        assert CheckRequest.model_validate(example).model_dump() == example

    @pytest.mark.parametrize("example", _result_examples())
    def test_every_result_example_is_accepted(self, example: Any) -> None:
        assert CheckResult.model_validate(example).model_dump(mode="json") == example

    @pytest.mark.parametrize("example", _error_examples())
    def test_every_error_example_is_accepted(self, example: Any) -> None:
        dumped = ErrorResponse.model_validate(example).model_dump(mode="json", exclude_none=True)
        assert dumped == example

    @pytest.mark.parametrize("number", ["007", "+7", "-0"])
    def test_number_pattern_rejects_non_plain_form(self, number: str) -> None:
        with pytest.raises(ValidationError):
            CheckResult.model_validate({"number": number, "classification": "ODD"})

    def test_large_number_survives_round_trip_through_request(self) -> None:
        original = CheckRequest(entry=LARGE_NUMBER)
        request = CheckRequest.model_validate_json(original.model_dump_json())
        assert request.entry == LARGE_NUMBER

    def test_large_number_survives_round_trip_through_result(self) -> None:
        original = CheckResult.model_validate({"number": LARGE_NUMBER, "classification": "EVEN"})
        result = CheckResult.model_validate_json(original.model_dump_json())
        assert result.number == LARGE_NUMBER
