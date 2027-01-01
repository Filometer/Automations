"""Upload endpoint. Run with: python -m uvicorn app.api:app"""

import os
import uuid
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile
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


def process(path: Path) -> tuple[ExtractionResult, Decision]:
    """Read the file, match it and save the outcome."""
    client = make_client()
    result = extract(path, client, os.environ["GEMINI_MODEL"])
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=15) as connection:
        decision = reconcile(result, db.open_orders(connection))
        db.save(connection, result, decision, path.relative_to(ROOT).as_posix())
    return result, decision


@app.post("/upload-receipt", response_model=UploadResponse)
def upload_receipt(file: UploadFile) -> UploadResponse:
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
        result, decision = process(path)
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
