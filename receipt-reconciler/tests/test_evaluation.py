from app.evaluation import accuracy, compare
from app.schemas import ExtractionResult, GroundTruthRecord

VALUES = {
    "document_type": "handwritten_receipt",
    "vendor_name": "Mama Nkechi Provisions",
    "amount": "17250.00",
}
TRUTH = GroundTruthRecord(file_name="a.jpg", **VALUES)


def test_wrong_and_unreadable_files_lower_the_score():
    right = ExtractionResult(**VALUES, confidence_score=9)
    wrong = right.model_copy(update={"amount": 1})
    scores = [compare(TRUTH, right), compare(TRUTH, wrong), compare(TRUTH, None)]
    result = accuracy(scores)
    assert round(result["amount"]) == 33
    assert round(result["vendor"]) == 67
