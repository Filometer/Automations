import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas import ExtractionResult, GroundTruthRecord
from scripts.validate_ground_truth import find_problems

VALID = {
    "document_type": "transfer_screenshot",
    "vendor_name": "  Adebayo Foods Ltd ",
    "amount": "45000.00",
    "currency": "₦",
    "confidence_score": 9,
}
EXAMPLE = Path(__file__).parent.parent / "data" / "ground_truth.example.json"


def test_valid_extraction_is_cleaned():
    result = ExtractionResult.model_validate(VALID)
    assert result.vendor_name == "Adebayo Foods Ltd"
    assert result.amount == Decimal("45000.00")
    assert result.currency == "NGN"


@pytest.mark.parametrize(
    "change",
    [{"amount": "0"}, {"amount": "10.999"}, {"vendor_name": "   "},
     {"confidence_score": 11}, {"currency": "naira!"}],
)
def test_bad_values_are_rejected(change):
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate(VALID | change)


def test_example_ground_truth_matches_schema():
    for raw in json.loads(EXAMPLE.read_text("utf-8")):
        GroundTruthRecord.model_validate(raw)


def test_validator_reports_missing_files(tmp_path):
    problems = find_problems(EXAMPLE, tmp_path)
    assert len(problems) == 2
    assert all("missing file" in p for p in problems)
