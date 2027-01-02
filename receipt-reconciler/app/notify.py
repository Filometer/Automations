"""Tell a customer on Telegram that their payment was approved."""

import json
import os
import urllib.request
from decimal import Decimal


def approval_message(amount: Decimal, balance: Decimal) -> str:
    text = f"Your payment of NGN {amount:,.2f} is confirmed."
    if balance > 0:
        return f"{text} Balance left: NGN {balance:,.2f}. Thank you."
    return f"{text} Your order is fully paid. Thank you."


def send_telegram(chat_id: int, text: str) -> bool:
    """Return False if the message could not be sent. Never shows the token."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return False
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat_id, "text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status == 200
    except (OSError, ValueError):
        return False
