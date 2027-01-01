"""One place to set up the Gemini client."""

import os

from google import genai
from google.genai import types


def make_client() -> genai.Client:
    """Client that waits and retries when Google is busy."""
    return genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(
            timeout=120_000,  # milliseconds, per attempt
            retry_options=types.HttpRetryOptions(
                attempts=4,
                initial_delay=2.0,
                max_delay=20.0,
                http_status_codes=[429, 500, 502, 503, 504],
            ),
        ),
    )
