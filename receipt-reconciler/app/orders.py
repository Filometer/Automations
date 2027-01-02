"""Record what a customer owes."""

from datetime import date
from decimal import Decimal, InvalidOperation

import psycopg


def parse_amount(text: str) -> Decimal:
    """Accept '45,000' or '45000.50'. Raise ValueError for anything else."""
    try:
        amount = Decimal(text.replace(",", "").strip())
    except InvalidOperation:
        raise ValueError("Enter the amount as a number, such as 45000") from None
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Enter an amount above zero")
    if amount != amount.quantize(Decimal("0.01")) or amount >= Decimal("1e12"):
        raise ValueError("Enter a normal naira amount, with at most 2 decimal places")
    return amount


def add_order(
    connection: psycopg.Connection, customer: str, amount: Decimal, order_date: date
) -> int:
    name = " ".join(customer.split())
    if not name:
        raise ValueError("Enter the customer's name")
    return connection.execute(
        "insert into expected_orders (vendor_name, expected_amount, order_date) "
        "values (%s, %s, %s) returning id",
        (name, amount, order_date),
    ).fetchone()[0]
