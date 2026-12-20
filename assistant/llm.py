"""Talk to Gemini, and remember its answers.

Every answer is saved in data/llm_cache. Asking the same thing again is free,
and an evaluation that stops at the daily limit can continue the next day.
"""

import hashlib
import json
from functools import lru_cache
from typing import TypeVar

import httpx2  # the network library google-genai uses
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from etl.config import PROJECT_DIR, setting

CACHE_DIR = PROJECT_DIR / "data" / "llm_cache"
DEFAULT_MODEL = "gemini-3.5-flash-lite"

Answer = TypeVar("Answer", bound=BaseModel)


class LLMUnavailable(Exception):
    """Gemini could not answer. The message says what to do."""


class LLMQuotaReached(LLMUnavailable):
    """The free or paid limit has been reached."""


def model_name() -> str:
    return setting("GEMINI_MODEL", DEFAULT_MODEL)


@lru_cache
def client() -> genai.Client:
    return genai.Client(api_key=setting("GEMINI_API_KEY"))


def ask_gemini(instructions: str, prompt: str, schema: dict) -> str:
    """One call to Gemini. Returns JSON text."""
    try:
        response = client().models.generate_content(
            model=model_name(),
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=instructions,
                response_mime_type="application/json",
                response_json_schema=schema,
            ),
        )
    except errors.APIError as error:
        if error.code == 429:
            raise LLMQuotaReached(
                "The Gemini limit has been reached. Wait a minute, or try again tomorrow "
                "if the daily limit is used up. Finished answers are saved."
            ) from error
        if error.code == 404:
            raise LLMUnavailable(
                f"The model {model_name()} was not found. "
                "Choose a current one from Google AI Studio and set GEMINI_MODEL in .env."
            ) from error
        if error.code in (400, 401, 403):
            raise LLMUnavailable(
                f"Gemini refused the request ({error.code}): {error.message}\n"
                "If this is about the key, check GEMINI_API_KEY in .env."
            ) from error
        raise LLMUnavailable(f"Gemini is not available right now ({error.code}).") from error
    except httpx2.HTTPError as error:
        raise LLMUnavailable("Could not reach Gemini. Check your internet connection.") from error
    if not response.text:
        raise LLMUnavailable("Gemini returned an empty answer.")
    return response.text


def ask_json(instructions: str, prompt: str, answer_type: type[Answer]) -> Answer:
    """Ask Gemini for an answer in a fixed shape, using the saved copy if there is one."""
    schema = answer_type.model_json_schema()
    key = json.dumps([model_name(), instructions, prompt, schema], sort_keys=True)
    saved = CACHE_DIR / f"{hashlib.sha256(key.encode()).hexdigest()}.json"

    if saved.exists():
        return answer_type.model_validate_json(saved.read_text(encoding="utf-8"))

    reply = ask_gemini(instructions, prompt, schema)
    try:
        answer = answer_type.model_validate_json(reply)
    except ValidationError as error:
        raise LLMUnavailable("Gemini's answer did not have the expected format.") from error

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    saved.write_text(reply, encoding="utf-8")
    return answer
