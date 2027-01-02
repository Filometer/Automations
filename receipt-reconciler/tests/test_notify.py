from decimal import Decimal

from app.notify import approval_message, send_telegram


def test_message_says_what_is_left():
    assert "Balance left: NGN 25,000.00" in approval_message(Decimal("20000"), Decimal("25000"))
    assert "fully paid" in approval_message(Decimal("850"), Decimal("0"))


def test_nothing_is_sent_without_a_token(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    assert send_telegram(1, "hi") is False
