"""Shared Google Gemini API helper for structured JSON & vision calls."""

import mimetypes
from pathlib import Path
from typing import Type, TypeVar

from pydantic import BaseModel

from app.config import settings

T = TypeVar("T", bound=BaseModel)


class GeminiUnavailableError(RuntimeError):
    """Raised when Gemini API is unconfigured or fails so agents can fall back cleanly."""


def is_gemini_configured() -> bool:
    return bool(settings.gemini_api_key and settings.gemini_api_key.strip())


def generate_structured(
    *,
    prompt: str,
    response_schema: Type[T],
    image_path: Path | None = None,
    system_instruction: str | None = None,
) -> T:
    """Invoke Gemini with strict Pydantic JSON schema output."""
    if not is_gemini_configured():
        raise GeminiUnavailableError("GEMINI_API_KEY is not configured.")

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise GeminiUnavailableError(f"google-genai SDK unavailable: {exc}") from exc

    contents: list[object] = []
    if image_path is not None:
        if not image_path.exists():
            raise GeminiUnavailableError(f"Image file not found: {image_path}")
        mime_type, _ = mimetypes.guess_type(str(image_path))
        contents.append(
            types.Part.from_bytes(
                data=image_path.read_bytes(),
                mime_type=mime_type or "image/png",
            )
        )
    contents.append(prompt)

    config_kwargs: dict[str, object] = {
        "response_mime_type": "application/json",
        "response_schema": response_schema,
        "temperature": 0.15,
    }
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction

    try:
        client = genai.Client(api_key=settings.gemini_api_key.strip())
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        if not response.text:
            raise GeminiUnavailableError("Empty response returned by Gemini API.")
        return response_schema.model_validate_json(response.text)
    except GeminiUnavailableError:
        raise
    except Exception as exc:
        raise GeminiUnavailableError(f"Gemini API call failed: {exc}") from exc
