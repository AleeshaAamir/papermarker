"""Step 5: Handwriting OCR Engine with readability gating."""

from pathlib import Path
from pydantic import BaseModel, Field

from app.agents.gemini_client import GeminiUnavailableError, generate_structured
from app.config import settings
from app.schemas import OCROutput


class _GeminiOCRSchema(BaseModel):
    extracted_text: str
    confidence: int = Field(ge=0, le=100)
    is_readable: bool
    flags: list[str] = Field(default_factory=list)


def run_ocr(
    *,
    image_path: Path,
    fallback_text: str = "",
    fallback_confidence: int = 88,
    force_fallback: bool = False,
    ocr_override: str | None = None,
) -> OCROutput:
    """Convert handwritten scanned answer sheet image to digital text."""
    if ocr_override is not None and ocr_override.strip():
        return OCROutput(
            extracted_text=ocr_override.strip(),
            confidence=98,
            is_readable=True,
            flags=["Manual text override supplied for testing"],
            mode="manual_override",
        )

    if not force_fallback:
        try:
            prompt = (
                "You are an academic exam OCR engine. Transcribe the student's handwritten "
                "answer from the scanned answer sheet image verbatim. Do NOT correct grammar "
                "or fill in missing concepts. Ignore the printed header line starting with 'UUID:'. "
                "Estimate OCR legibility confidence from 0 to 100. If the handwriting is heavily "
                "smudged, blank, or illegible (confidence below 60), set is_readable=false and "
                "include a clear reason in flags."
            )
            result = generate_structured(
                prompt=prompt,
                response_schema=_GeminiOCRSchema,
                image_path=image_path,
            )
            readable = result.is_readable and result.confidence >= settings.ocr_confidence_threshold
            flags = list(result.flags)
            if not readable and not flags:
                flags.append(
                    f"OCR confidence ({result.confidence}%) below threshold ({settings.ocr_confidence_threshold}%)."
                )
            return OCROutput(
                extracted_text=result.extracted_text.strip(),
                confidence=result.confidence,
                is_readable=readable,
                flags=flags,
                mode="gemini",
            )
        except GeminiUnavailableError:
            pass

    # Deterministic offline fallback for demo continuity
    text = fallback_text.strip()
    if not text:
        text = (
            "[Offline Demo OCR] Scanned handwritten sheet detected. Add GEMINI_API_KEY in "
            "backend/.env for live vision transcription of newly uploaded images."
        )
        conf = 82
    else:
        conf = fallback_confidence

    readable = conf >= settings.ocr_confidence_threshold
    flags: list[str] = ["Executed in Offline Demo Fallback mode"]
    if not readable:
        flags.append(
            f"Low legibility ({conf}% < {settings.ocr_confidence_threshold}% threshold) — routed to manual review."
        )

    return OCROutput(
        extracted_text=text,
        confidence=conf,
        is_readable=readable,
        flags=flags,
        mode="offline_fallback",
    )
