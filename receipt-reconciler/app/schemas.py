"""Data shapes shared by extraction, matching, the API and the evals."""

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentType(str, Enum):
    HANDWRITTEN_RECEIPT = "handwritten_receipt"
    PDF_INVOICE = "pdf_invoice"
    TRANSFER_SCREENSHOT = "transfer_screenshot"


class LineItem(BaseModel):
    description: str
    quantity: Decimal | None = Field(default=None, gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    total: Decimal | None = Field(default=None, ge=0)


class ReceiptFields(BaseModel):
    """Facts printed on the document. Money is Decimal, never float."""

    model_config = ConfigDict(str_strip_whitespace=True)

    document_type: DocumentType
    vendor_name: str = Field(min_length=1)
    amount: Decimal = Field(gt=0, decimal_places=2)
    currency: str = Field(default="NGN", pattern=r"^[A-Z]{3}$")
    transaction_date: date | None = None
    transaction_ref: str | None = None
    line_items: list[LineItem] = Field(default_factory=list)

    @field_validator("currency", mode="before")
    @classmethod
    def normalise_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        return "NGN" if cleaned in {"₦", "N", "NAIRA"} else cleaned


class ExtractionResult(ReceiptFields):
    """What the vision model returns."""

    confidence_score: int = Field(ge=1, le=10)


class GroundTruthRecord(ReceiptFields):
    """The correct answer for one test file, typed by a human."""

    file_name: str = Field(min_length=1)
