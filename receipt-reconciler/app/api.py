"""Upload endpoint. Run with: python -m uvicorn app.api:app"""

import os
import secrets
import uuid
from dataclasses import replace
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, Header, HTTPException, UploadFile
from google.genai import errors
from pydantic import BaseModel

from app import db
from app.extractor import MEDIA_TYPES, ExtractionError, extract
from app.gemini import make_client
from app.matching import Decision, reconcile
from app.schemas import ExtractionResult

ROOT = Path(__file__).parent.parent
UPLOAD_DIR = ROOT / "uploads"
MAX_BYTES = 10 * 1024 * 1024

load_dotenv(ROOT / ".env")
app = FastAPI(title="Receipt Reconciler")


class UploadResponse(BaseModel):
    extracted: ExtractionResult
    order_id: int | None
    needs_review: bool
    reasons: list[str]


def check_key(x_api_key: str = Header(default="")) -> None:
    """When API_KEY is set in .env, every upload must send it."""
    expected = os.getenv("API_KEY", "")
    if expected and not secrets.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "Missing or wrong API key")


def hold_for_owner(decision: Decision) -> Decision:
    """A customer's screenshot is a claim, not proof of payment."""
    reason = "sent by a customer: confirm the money arrived"
    return replace(decision, reasons=(*decision.reasons, reason))


def process(
    path: Path, from_customer: bool, chat_id: int | None
) -> tuple[ExtractionResult, Decision]:
    """Read the file, match it and save the outcome."""
    client = make_client()
    result = extract(path, client, os.environ["GEMINI_MODEL"])
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=15) as connection:
        decision = reconcile(result, db.open_orders(connection))
        if from_customer:
            decision = hold_for_owner(decision)
        db.save(connection, result, decision, path.relative_to(ROOT).as_posix(), chat_id)
    return result, decision


@app.post(
    "/upload-receipt", response_model=UploadResponse, dependencies=[Depends(check_key)]
)
def upload_receipt(
    file: UploadFile,
    from_customer: bool = Form(False),
    chat_id: int | None = Form(None),
) -> UploadResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in MEDIA_TYPES:
        raise HTTPException(415, "Send a JPG, PNG, WEBP or PDF file")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 10 MB")

    UPLOAD_DIR.mkdir(exist_ok=True)
    path = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"  # never trust the sent name
    path.write_bytes(data)
    saved = False
    try:
        result, decision = process(path, from_customer, chat_id)
        saved = True
    except db.DuplicateReceipt:
        raise HTTPException(409, "This transaction reference is already recorded")
    except ExtractionError as error:
        raise HTTPException(422, str(error))
    except errors.APIError:
        raise HTTPException(503, "The AI model is unavailable. Try again shortly")
    finally:
        if not saved:
            path.unlink(missing_ok=True)

    return UploadResponse(
        extracted=result,
        order_id=decision.order_id,
        needs_review=decision.needs_review,
        reasons=list(decision.reasons),
    )
