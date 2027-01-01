"""Read a file, match it to an order and optionally save the outcome.

Usage: python -m scripts.reconcile FILE          (shows the decision only)
       python -m scripts.reconcile FILE --save   (also writes to the database)
"""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from app import db
from app.extractor import ExtractionError, extract
from app.matching import reconcile


def main() -> int:
    load_dotenv(Path(__file__).parent.parent / ".env", override=True)
    args = sys.argv[1:]
    save = "--save" in args
    files = [a for a in args if a != "--save"]
    if len(files) != 1 or not Path(files[0]).is_file():
        print("Give the path to one existing file, then --save if you want it stored")
        return 1
    path = Path(files[0])
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=120_000),  # milliseconds
    )
    print("Reading...", flush=True)
    try:
        result = extract(path, client, os.environ["GEMINI_MODEL"])
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=15) as conn:
            decision = reconcile(result, db.open_orders(conn))
            if save:
                db.save(conn, result, decision, path.as_posix())
    except db.DuplicateReceipt as error:
        print(f"Not saved: reference {error} is already recorded")
        return 1
    except (ExtractionError, errors.APIError) as error:
        print(f"Failed: {error}")
        return 1
    print(f"Read:    {result.vendor_name}, {result.currency} {result.amount}")
    print(f"Order:   {decision.order_id or 'none'}")
    print(f"Result:  {'NEEDS REVIEW' if decision.needs_review else 'MATCHED'}")
    for reason in decision.reasons:
        print(f"         - {reason}")
    print("Saved." if save else "Not saved (add --save to store it).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
