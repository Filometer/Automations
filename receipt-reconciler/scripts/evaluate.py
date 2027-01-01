"""Score the model on every file in data/ground_truth.json.

Usage: python -m scripts.evaluate
"""

import json
import os
import sys
import time
from pathlib import Path

import httpx2
from dotenv import load_dotenv
from google.genai import errors

from app.evaluation import FIELDS, accuracy, compare
from app.extractor import ExtractionError, extract
from app.gemini import make_client
from app.schemas import GroundTruthRecord
from scripts.validate_ground_truth import find_problems

ROOT = Path(__file__).parent.parent
PAUSE_SECONDS = 5  # stays gentle on free-tier limits


def main() -> int:
    load_dotenv(ROOT / ".env", override=True)
    truth_file = ROOT / "data" / "ground_truth.json"
    samples = ROOT / "data" / "samples"
    if not truth_file.is_file():
        print("data/ground_truth.json not found. See the README.")
        return 1
    if problems := find_problems(truth_file, samples):
        print("\n".join(problems))
        return 1
    records = [
        GroundTruthRecord.model_validate(raw)
        for raw in json.loads(truth_file.read_text("utf-8"))
    ]
    if not records:
        print("data/ground_truth.json has no records.")
        return 1

    client = make_client()
    model = os.environ["GEMINI_MODEL"]
    scores, skipped = [], []
    for number, truth in enumerate(records, start=1):
        print(f"{number}/{len(records)} {truth.file_name}", end=" ", flush=True)
        try:
            got = extract(samples / truth.file_name, client, model)
        except ExtractionError as error:
            got = None
            print(f"[unreadable: {error}]", end=" ")
        except (errors.APIError, httpx2.HTTPError) as error:
            # Google or the network failed, which says nothing about accuracy.
            skipped.append(truth.file_name)
            print(f"skipped ({type(error).__name__})")
            continue
        score = compare(truth, got)
        scores.append(score)
        wrong = [field for field in FIELDS if not score[field]]
        print("ok" if not wrong else f"wrong: {', '.join(wrong)}")
        if number < len(records):
            time.sleep(PAUSE_SECONDS)

    if scores:
        print(f"\nModel: {model}   Files scored: {len(scores)}\n")
        print("| Field | Accuracy |\n|---|---|")
        for field, value in accuracy(scores).items():
            print(f"| {field.capitalize().replace('Vendor', 'Customer')} | {value:.0f}% |")
    if skipped:
        print(f"\nNot scored: {', '.join(skipped)}. Run again before quoting results.")
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
