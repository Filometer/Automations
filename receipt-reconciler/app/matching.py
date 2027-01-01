"""Decide which expected order a receipt pays, and whether a person must check it."""

from dataclasses import dataclass
from decimal import Decimal

from rapidfuzz import fuzz, utils

from app.schemas import ExtractionResult

NAME_THRESHOLD = 85  # similarity out of 100
AMOUNT_TOLERANCE = Decimal("1.00")
MIN_CONFIDENCE = 8
COMPANY_WORDS = {"ltd", "limited", "plc", "nig", "nigeria", "enterprises"}


@dataclass(frozen=True)
class Order:
    id: int
    vendor_name: str
    expected_amount: Decimal


@dataclass(frozen=True)
class Decision:
    order_id: int | None
    reasons: tuple[str, ...]  # empty means safe to accept automatically

    @property
    def needs_review(self) -> bool:
        return bool(self.reasons)


def _clean(name: str) -> str:
    words = utils.default_process(name).split()
    return " ".join(w for w in words if w not in COMPANY_WORDS) or " ".join(words)


def name_score(first: str, second: str) -> float:
    return fuzz.token_sort_ratio(_clean(first), _clean(second))


def reconcile(result: ExtractionResult, open_orders: list[Order]) -> Decision:
    reasons: list[str] = []
    if result.confidence_score < MIN_CONFIDENCE:
        reasons.append(f"low confidence ({result.confidence_score}/10)")
    if result.currency != "NGN":
        reasons.append(f"currency is {result.currency}, not NGN")

    matches = [
        order for order in open_orders
        if name_score(result.vendor_name, order.vendor_name) >= NAME_THRESHOLD
    ]
    if not matches:
        return Decision(None, (*reasons, "no open order for this customer"))

    def gap(order: Order) -> Decimal:
        return abs(order.expected_amount - result.amount)

    best = min(matches, key=gap)
    if sum(gap(order) == gap(best) for order in matches) > 1:
        return Decision(None, (*reasons, "more than one order fits"))
    if gap(best) > AMOUNT_TOLERANCE:
        kind = "partial payment" if result.amount < best.expected_amount else "overpayment"
        reasons.append(f"{kind}: expected {best.expected_amount}, got {result.amount}")
    return Decision(best.id, tuple(reasons))
