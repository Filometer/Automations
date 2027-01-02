"""Database actions a person takes on flagged receipts."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import psycopg
from psycopg.rows import dict_row

from app.db import DuplicateReceipt
from app.matching import AMOUNT_TOLERANCE


@dataclass(frozen=True)
class Correction:
    order_id: int
    vendor_name: str
    amount: Decimal
    transaction_date: date | None
    transaction_ref: str | None


def pending(connection: psycopg.Connection) -> list[dict]:
    with connection.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(
            "select * from reconciled_receipts where needs_review order by id"
        ).fetchall()


def approve(connection: psycopg.Connection, receipt_id: int, fix: Correction) -> str:
    """Save the corrected receipt and return the order's new status."""
    order = connection.execute(
        "select expected_amount, status from expected_orders where id = %s for update",
        (fix.order_id,),
    ).fetchone()
    if order is not None and order[1] == "paid":
        raise LookupError(
            f"Order {fix.order_id} is already paid. Delete this copy or choose another order"
        )
    try:
        updated = connection.execute(
            "update reconciled_receipts set order_id = %s, extracted_vendor = %s, "
            "extracted_amount = %s, currency = 'NGN', transaction_date = %s, "
            "transaction_ref = %s, needs_review = false "
            "where id = %s and needs_review",
            (fix.order_id, fix.vendor_name, fix.amount, fix.transaction_date,
             fix.transaction_ref or None, receipt_id),
        ).rowcount
    except psycopg.errors.UniqueViolation as error:
        raise DuplicateReceipt(fix.transaction_ref) from error
    if order is None or updated != 1:
        raise LookupError("This receipt or order is no longer available")

    paid = connection.execute(
        "select sum(extracted_amount) from reconciled_receipts "
        "where order_id = %s and not needs_review",
        (fix.order_id,),
    ).fetchone()[0]
    status = "paid" if paid >= order[0] - AMOUNT_TOLERANCE else "partial"
    connection.execute(
        "update expected_orders set status = %s where id = %s", (status, fix.order_id)
    )
    return status


def balance(connection: psycopg.Connection, order_id: int) -> Decimal:
    """What is still owed on an order after approved receipts."""
    return connection.execute(
        "select greatest(o.expected_amount - coalesce(sum(r.extracted_amount), 0), 0) "
        "from expected_orders o left join reconciled_receipts r "
        "on r.order_id = o.id and not r.needs_review "
        "where o.id = %s group by o.id",
        (order_id,),
    ).fetchone()[0]


def reject(connection: psycopg.Connection, receipt_id: int) -> None:
    """Delete a flagged receipt, such as a second copy. Orders are not changed."""
    connection.execute(
        "delete from reconciled_receipts where id = %s and needs_review", (receipt_id,)
    )
