"""Read open orders and save reconciled receipts."""

import psycopg

from app.matching import Decision, Order
from app.schemas import ExtractionResult


class DuplicateReceipt(Exception):
    """This transaction reference has already been saved."""


def open_orders(connection: psycopg.Connection) -> list[Order]:
    rows = connection.execute(
        "select id, vendor_name, expected_amount from expected_orders "
        "where status <> 'paid' order by id for update"
    ).fetchall()
    return [Order(*row) for row in rows]


def save(
    connection: psycopg.Connection,
    result: ExtractionResult,
    decision: Decision,
    image: str,
) -> None:
    """Record the receipt. Only a clean match marks its order as paid."""
    try:
        connection.execute(
            "insert into reconciled_receipts (order_id, extracted_vendor, "
            "extracted_amount, currency, transaction_date, transaction_ref, "
            "confidence_score, needs_review, raw_image_url) "
            "values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (decision.order_id, result.vendor_name, result.amount, result.currency,
             result.transaction_date, result.transaction_ref or None,
             result.confidence_score, decision.needs_review, image),
        )
    except psycopg.errors.UniqueViolation as error:
        raise DuplicateReceipt(result.transaction_ref) from error
    if not decision.needs_review:
        connection.execute(
            "update expected_orders set status = 'paid' where id = %s",
            (decision.order_id,),
        )
