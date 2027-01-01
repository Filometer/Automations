"""Read one file and print what the model found.

Usage: python -m scripts.extract data/samples/001_opay.jpg
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from app.extractor import ExtractionError, extract


def main() -> int:
    load_dotenv(Path(__file__).parent.parent / ".env", override=True)
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print("Give the path to one existing file, for example data/samples/001.jpg")
        return 1
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=120_000),  # milliseconds
    )
    print("Reading...", flush=True)
    try:
        result = extract(Path(sys.argv[1]), client, os.environ["GEMINI_MODEL"])
    except (ExtractionError, errors.APIError) as error:
        print(f"Failed: {error}")
        return 1
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
