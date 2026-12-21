import pytest

from src.exceptions.entry_refused_exception import EntryRefusedError
from src.exceptions.errorcodes.errorcodes import ErrorCode
from src.models.odd_even_check_models import Classification
from src.services.odd_even_classifier import classify


class TestB02ClassifyWholeNumber:
    @pytest.mark.parametrize(
        ("entry", "number", "classification"),
        [
            ("8", "8", Classification.EVEN),
            ("7", "7", Classification.ODD),
            ("0", "0", Classification.EVEN),
            ("-3", "-3", Classification.ODD),
            ("-4", "-4", Classification.EVEN),
            ("-0", "0", Classification.EVEN),
            (" 5 ", "5", Classification.ODD),
            ("+5", "5", Classification.ODD),
            ("007", "7", Classification.ODD),
            (
                "123456789012345678901234567890",
                "123456789012345678901234567890",
                Classification.EVEN,
            ),
            ("000", "0", Classification.EVEN),
        ],
    )
    def test_whole_number_is_classified(
        self, entry: str, number: str, classification: Classification
    ) -> None:
        result = classify(entry)

        assert result.number == number
        assert result.classification == classification


class TestB02RefuseEntry:
    @pytest.mark.parametrize(
        ("entry", "code"),
        [
            ("", ErrorCode.ENTRY_EMPTY),
            ("   ", ErrorCode.ENTRY_EMPTY),
            ("abc", ErrorCode.ENTRY_NOT_A_NUMBER),
            ("#", ErrorCode.ENTRY_NOT_A_NUMBER),
            ("1e3", ErrorCode.ENTRY_NOT_A_NUMBER),
            ("1,000", ErrorCode.ENTRY_NOT_A_NUMBER),
            ("1 000", ErrorCode.ENTRY_NOT_A_NUMBER),
            ("+", ErrorCode.ENTRY_NOT_A_NUMBER),
            ("4.5", ErrorCode.ENTRY_NOT_WHOLE),
            ("4.0", ErrorCode.ENTRY_NOT_WHOLE),
            ("-4.", ErrorCode.ENTRY_NOT_WHOLE),
        ],
    )
    def test_entry_is_refused_with_its_code(self, entry: str, code: ErrorCode) -> None:
        with pytest.raises(EntryRefusedError) as refused:
            classify(entry)

        assert refused.value.code == code
