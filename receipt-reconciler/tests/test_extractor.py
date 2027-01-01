import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.extractor import ExtractionError, build_prompt, extract

REPLY = {
    "document_type": "handwritten_receipt",
    "vendor_name": "Mama Nkechi Provisions",
    "amount": "17250.00",
    "currency": "NGN",
    "transaction_date": "2026-12-21",
    "transaction_ref": None,
    "line_items": [],
    "confidence_score": 9,
}


def fake_client(reply):
    def generate_content(**_):
        return SimpleNamespace(text=json.dumps(reply))

    return SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))


def test_reply_becomes_a_checked_result(tmp_path):
    file = tmp_path / "receipt.JPG"
    file.write_bytes(b"image")
    result = extract(file, fake_client(REPLY), "test-model")
    assert result.amount == Decimal("17250.00")


def test_bad_amount_is_reported(tmp_path):
    file = tmp_path / "receipt.png"
    file.write_bytes(b"image")
    with pytest.raises(ExtractionError, match="amount"):
        extract(file, fake_client(REPLY | {"amount": "unreadable"}), "test-model")


def test_unsupported_file_is_rejected(tmp_path):
    with pytest.raises(ExtractionError, match="Unsupported"):
        extract(tmp_path / "notes.docx", fake_client(REPLY), "test-model")


def test_own_business_name_is_added_to_the_prompt(monkeypatch):
    monkeypatch.setenv("BUSINESS_NAME", "Example Stores")
    assert "'Example Stores'" in build_prompt()
    monkeypatch.delenv("BUSINESS_NAME")
    assert "being paid is" not in build_prompt()
