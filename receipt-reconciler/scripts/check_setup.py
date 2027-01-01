"""Check the database and Gemini settings in .env without showing secrets.

Usage: python -m scripts.check_setup
"""

import os
import sys
from collections.abc import Callable
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from google import genai
from google.genai import types

ENV_FILE = Path(__file__).parent.parent / ".env"


def hide_secrets(text: str) -> str:
    url = os.getenv("DATABASE_URL", "")
    password = url.rpartition("@")[0].partition("://")[2].partition(":")[2]
    for secret in (url, password, os.getenv("GEMINI_API_KEY", "")):
        if secret:
            text = text.replace(secret, "***")
    return text


def require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is empty in .env")
    return value


def check_database() -> str:
    with psycopg.connect(require("DATABASE_URL"), connect_timeout=15) as connection:
        row = connection.execute("select count(*) from expected_orders").fetchone()
    return f"connected, {row[0]} expected orders"


def check_gemini() -> str:
    client = genai.Client(
        api_key=require("GEMINI_API_KEY"),
        http_options=types.HttpOptions(timeout=30_000),  # milliseconds
    )
    model = require("GEMINI_MODEL")
    client.models.generate_content(model=model, contents="Reply with OK")
    return f"{model} answered"


def run(name: str, check: Callable[[], str]) -> bool:
    print(f"...    {name}: checking", flush=True)
    try:
        print(f"[OK]   {name}: {check()}")
        return True
    except Exception as error:  # report every failure, then run the next check
        print(f"[FAIL] {name}: {type(error).__name__}: {hide_secrets(str(error))}")
        return False


def main() -> int:
    load_dotenv(ENV_FILE, override=True)
    results = [run("Database", check_database), run("Gemini", check_gemini)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
