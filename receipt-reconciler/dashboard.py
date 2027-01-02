"""Review screen. Run with: python -m streamlit run dashboard.py"""

import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg
import streamlit as st
from dotenv import load_dotenv

from app import orders as order_book
from app import review
from app.db import DuplicateReceipt
from app.notify import approval_message, send_telegram

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=15)


st.set_page_config(
    page_title="Receipt review", layout="wide", initial_sidebar_state="expanded"
)
st.title("Receipts to review")
if message := st.session_state.pop("message", None):
    st.success(message)

with st.sidebar:
    st.header("Add an order")
    with st.form("add_order", clear_on_submit=False):
        customer = st.text_input("Customer name", help="As it appears on their transfers")
        owed_text = st.text_input("Amount (NGN)")
        order_day = st.date_input("Order date")
        if st.form_submit_button("Add order"):
            try:
                value = order_book.parse_amount(owed_text)
                with connect() as connection:
                    new_id = order_book.add_order(connection, customer, value, order_day)
                st.success(f"Order {new_id} added: {customer.strip()}, NGN {value:,.2f}")
            except ValueError as error:
                st.error(str(error))

with connect() as connection:
    receipts = review.pending(connection)
    orders = connection.execute(
        "select id, vendor_name, expected_amount, status from expected_orders "
        "order by id"
    ).fetchall()

if not receipts:
    st.info("Nothing is waiting for review.")
    st.stop()

by_id = {row["id"]: row for row in receipts}
receipt_id = st.selectbox(
    f"{len(receipts)} waiting",
    list(by_id),
    format_func=lambda i: (
        f"#{i}: {by_id[i]['extracted_vendor']}, NGN {by_id[i]['extracted_amount']}"
    ),
)
row = by_id[receipt_id]
labels = {o[0]: f"{o[0]}: {o[1]}, NGN {o[2]} ({o[3]})" for o in orders}

left, right = st.columns(2)
with left:
    image = ROOT / (row["raw_image_url"] or "")
    if not image.is_file():
        st.warning("The original file is not on this computer.")
    elif image.suffix.lower() == ".pdf":
        st.download_button("Download the PDF", image.read_bytes(), image.name)
    else:
        st.image(str(image))

with right:
    st.caption(f"Model confidence: {row['confidence_score']}/10")
    if row["currency"] != "NGN":
        st.warning(f"Read as {row['currency']}. Enter the amount in naira.")
    vendor = st.text_input("Customer", row["extracted_vendor"], key=f"v{receipt_id}")
    amount = st.text_input("Amount (NGN)", str(row["extracted_amount"]), key=f"a{receipt_id}")
    when = st.date_input("Date", row["transaction_date"], key=f"d{receipt_id}")
    ref = st.text_input("Reference", row["transaction_ref"] or "", key=f"r{receipt_id}")
    order_ids = list(labels)
    order_id = st.selectbox(
        "Order",
        order_ids,
        index=order_ids.index(row["order_id"]) if row["order_id"] in order_ids else None,
        format_func=labels.get,
        placeholder="Choose an order",
        key=f"o{receipt_id}",
    )

    if st.button("Approve", type="primary"):
        try:
            value = Decimal(amount.replace(",", "").strip())
        except InvalidOperation:
            value = Decimal(0)
        if order_id is None:
            st.error("Choose an order first.")
        elif not value.is_finite() or value <= 0:
            st.error("Enter an amount above zero.")
        else:
            try:
                with connect() as connection:
                    status = review.approve(
                        connection,
                        receipt_id,
                        review.Correction(order_id, vendor.strip(), value, when, ref.strip()),
                    )
                    owed = review.balance(connection, order_id)
                note = f"Approved. Order {order_id} is now {status}."
                if chat_id := row["telegram_chat_id"]:
                    # Sent only after the approval has been saved.
                    sent = send_telegram(chat_id, approval_message(value, owed))
                    note += " Customer notified." if sent else " Could not message the customer."
                st.session_state["message"] = note
                st.rerun()
            except DuplicateReceipt:
                st.error("Another receipt already has this reference.")
            except LookupError as error:
                st.error(str(error))

    st.divider()
    sure = st.checkbox("This is a duplicate or a mistake", key=f"s{receipt_id}")
    if st.button("Delete receipt", disabled=not sure):
        with connect() as connection:
            review.reject(connection, receipt_id)
        st.session_state["message"] = "Receipt deleted."
        st.rerun()
