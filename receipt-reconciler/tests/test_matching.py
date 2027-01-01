from decimal import Decimal

import pytest

from app.matching import Order, reconcile
from app.schemas import ExtractionResult

ORDERS = [
    Order(1, "Adebayo Foods Ltd", Decimal("45000.00")),
    Order(3, "Mama Nkechi Provisions", Decimal("17250.00")),
]


def receipt(**changes):
    values = {
        "document_type": "handwritten_receipt",
        "vendor_name": "Mama Nkechi Provisions",
        "amount": "17250.00",
        "confidence_score": 10,
    }
    return ExtractionResult.model_validate(values | changes)


@pytest.mark.parametrize("name", ["MAMA NKECHI PROVISION", "Mama Nkechi Provisions Ltd"])
def test_spelling_variations_match(name):
    decision = reconcile(receipt(vendor_name=name), ORDERS)
    assert decision.order_id == 3
    assert not decision.needs_review


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"confidence_score": 7}, "low confidence"),
        ({"amount": "10000"}, "partial payment"),
        ({"amount": "20000"}, "overpayment"),
        ({"currency": "USD"}, "currency"),
        ({"vendor_name": "Mama Ngozi Stores"}, "no open order"),
    ],
)
def test_doubtful_receipts_are_flagged(changes, reason):
    decision = reconcile(receipt(**changes), ORDERS)
    assert decision.needs_review
    assert any(reason in r for r in decision.reasons)


def test_two_identical_orders_need_a_person():
    twice = [*ORDERS, Order(4, "Mama Nkechi Provisions", Decimal("17250.00"))]
    decision = reconcile(receipt(), twice)
    assert decision.order_id is None
    assert decision.needs_review
