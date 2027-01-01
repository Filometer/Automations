"""Compare what the model read with what a person typed."""

from app.matching import NAME_THRESHOLD, name_score
from app.schemas import ExtractionResult, GroundTruthRecord

FIELDS = ("amount", "vendor", "date", "currency", "reference", "document type")


def compare(truth: GroundTruthRecord, got: ExtractionResult | None) -> dict[str, bool]:
    """A file the model could not read counts as wrong on every field."""
    if got is None:
        return dict.fromkeys(FIELDS, False)
    return {
        "amount": got.amount == truth.amount,
        "vendor": name_score(got.vendor_name, truth.vendor_name) >= NAME_THRESHOLD,
        "date": got.transaction_date == truth.transaction_date,
        "currency": got.currency == truth.currency,
        "reference": (got.transaction_ref or "") == (truth.transaction_ref or ""),
        "document type": got.document_type == truth.document_type,
    }


def accuracy(scores: list[dict[str, bool]]) -> dict[str, float]:
    return {f: 100 * sum(s[f] for s in scores) / len(scores) for f in FIELDS}
