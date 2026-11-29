"""Handles uploaded image, PDF, and Word (.doc/.docx) answer sheets and metadata auto-fill."""

from io import BytesIO
from pathlib import Path
import re
import tempfile

import docx
from pydantic import BaseModel, Field
import pymupdf
from PIL import Image

from app.agents.gemini_client import GeminiUnavailableError, generate_structured
from app.sample_generator import render_answer_sheet_image

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".pdf", ".docx", ".doc"}


class InferredMetadata(BaseModel):
    """Auto-detected exam metadata inferred from an uploaded answer sheet."""

    subject: str
    question_number: int = Field(ge=1, default=1)
    max_marks: float = Field(gt=0, default=10.0)
    question_text: str
    marking_scheme: str
    extracted_chars: int = 0


def _extract_docx_text(raw_bytes: bytes) -> str:
    document = docx.Document(BytesIO(raw_bytes))
    chunks: list[str] = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                chunks.append(" | ".join(cells))
    return "\n".join(chunks).strip()


def _extract_legacy_doc_text(raw_bytes: bytes) -> str:
    """Best-effort text extraction for legacy .doc (or disguised .docx/.rtf) files."""
    if raw_bytes[:2] == b"PK":
        return _extract_docx_text(raw_bytes)

    if raw_bytes.lstrip().startswith(b"{\\rtf"):
        text = raw_bytes.decode("latin-1", errors="ignore")
        text = re.sub(r"\\[a-zA-Z]+\d* ?", " ", text)
        text = re.sub(r"[{}]", "", text)
        return re.sub(r"\s+", " ", text).strip()

    utf16_runs = re.findall(r"(?:[\x20-\x7e\r\n]\x00){12,}", raw_bytes)
    decoded = [run.decode("utf-16le", errors="ignore").strip() for run in utf16_runs]
    cleaned = [line for line in decoded if any(ch.isalpha() for ch in line)]
    if cleaned:
        return "\n".join(cleaned[:60]).strip()

    ascii_runs = re.findall(rb"[A-Za-z0-9 ,.;:()'\"/\-]{20,}", raw_bytes)
    return "\n".join(r.decode("latin-1", errors="ignore").strip() for r in ascii_runs[:50]).strip()


def _extract_pdf_text_and_preview(raw_bytes: bytes, preview_path: Path | None) -> str:
    """Extract text from all PDF pages and optionally save a 1-3 page PNG preview."""
    doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    try:
        page_images: list[Image.Image] = []
        extracted_pages: list[str] = []

        for page_index in range(len(doc)):
            page = doc.load_page(page_index)
            text = page.get_text("text").strip()
            if text:
                extracted_pages.append(text)

            if preview_path is not None and page_index < 3:
                pix = page.get_pixmap(dpi=140, alpha=False)
                page_images.append(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))

        if preview_path is not None:
            if not page_images:
                raise ValueError("Uploaded PDF contains no pages.")
            if len(page_images) == 1:
                combined = page_images[0]
            else:
                max_w = max(im.width for im in page_images)
                total_h = sum(im.height for im in page_images)
                combined = Image.new("RGB", (max_w, total_h), (255, 255, 255))
                y_offset = 0
                for im in page_images:
                    combined.paste(im, (0, y_offset))
                    y_offset += im.height
            preview_path.parent.mkdir(parents=True, exist_ok=True)
            combined.save(preview_path, format="PNG")

        return "\n\n".join(extracted_pages).strip()
    finally:
        doc.close()


def extract_document_text(raw_bytes: bytes, ext: str) -> str:
    """Extract readable digital text from PDF, DOCX, or DOC without side effects."""
    if ext == ".pdf":
        return _extract_pdf_text_and_preview(raw_bytes, preview_path=None)
    if ext == ".docx":
        return _extract_docx_text(raw_bytes)
    if ext == ".doc":
        return _extract_legacy_doc_text(raw_bytes)
    return ""


def _clean_filename_title(filename: str) -> str:
    stem = Path(filename or "Uploaded Sheet").stem
    cleaned = re.sub(r"[_\-]+", " ", stem).strip()
    return cleaned.title() if cleaned else "Uploaded Exam Paper"


def _heuristic_metadata(filename: str, text: str) -> InferredMetadata:
    title = _clean_filename_title(filename)

    # Detect subject / course code like CS-402 or SE 301
    course_match = re.search(
        r"\b([A-Z]{2,4}[-\s]?\d{3}(?:\s+[A-Za-z][A-Za-z &]{2,30})?)\b",
        text[:1500],
    )
    if course_match:
        subject = course_match.group(1).strip()
    elif any(w in title.lower() for w in ("full stack", "web", "react", "node")):
        subject = "Full Stack Web Development"
    else:
        subject = title[:48]

    # Detect Question Number
    q_match = re.search(r"\b(?:Question|Ques|Q)\.?\s*#?\s*(\d{1,2})\b", text[:2000], re.IGNORECASE)
    question_number = int(q_match.group(1)) if q_match else 1

    # Detect Max Marks
    marks_match = (
        re.search(r"(?:Total|Max(?:imum)?)\s*Marks?\s*[:\-]?\s*(\d+(?:\.\d+)?)", text[:2500], re.IGNORECASE)
        or re.search(r"\(\s*(?:Max\s*)?(\d+(?:\.\d+)?)\s*marks?\s*\)", text[:2500], re.IGNORECASE)
    )
    max_marks = float(marks_match.group(1)) if marks_match else (10.0 if "assign" in title.lower() else 5.0)
    max_marks = max(1.0, min(100.0, max_marks))

    # Extract explicit question prompt or build one from headings/key terms
    lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) > 8]
    q_lines = [
        ln for ln in lines[:35]
        if re.match(r"^(?:Q(?:uestion)?\s*\d+|Task\s*\d+|Problem\s*\d+|\d+[\.\)])", ln, re.IGNORECASE)
        or ln.endswith("?")
    ]
    if q_lines:
        question_text = " ".join(q_lines[:3])[:400]
    elif lines:
        snippet = " ".join(lines[:4])
        snippet = re.sub(r"\s+", " ", snippet)[:220].rstrip()
        question_text = f"Evaluate the submitted {title} response covering: {snippet}..."
    else:
        question_text = f"Evaluate the uploaded answer sheet ({title}) according to standard exam criteria."

    # Build a balanced rubric/marking scheme tailored to keywords in the paper
    keywords = re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{4,}\b", text[:3000])
    stop = {"about", "above", "after", "could", "every", "first", "found", "other", "should", "their", "there", "these", "those", "under", "using", "where", "which", "while", "would"}
    unique_kw: list[str] = []
    for kw in keywords:
        low = kw.lower()
        if low not in stop and low not in [u.lower() for u in unique_kw]:
            unique_kw.append(kw)
        if len(unique_kw) >= 6:
            break

    w1 = round(max_marks * 0.3, 2)
    w2 = round(max_marks * 0.3, 2)
    w3 = round(max_marks * 0.2, 2)
    w4 = round(max(0.5, max_marks - (w1 + w2 + w3)), 2)
    kw_hint = ", ".join(unique_kw[:4]) if unique_kw else "core subject concepts"
    kw_hint2 = ", ".join(unique_kw[2:6]) if len(unique_kw) > 2 else "technical explanation & examples"

    marking_scheme = (
        f"{w1} marks: Accurate definition and coverage of core concepts ({kw_hint}); "
        f"{w2} marks: Technical depth, methodology, and correctness ({kw_hint2}); "
        f"{w3} marks: Supporting examples, architecture, or problem-solving steps; "
        f"{w4} marks: Clarity, structure, and completeness."
    )

    return InferredMetadata(
        subject=subject,
        question_number=question_number,
        max_marks=max_marks,
        question_text=question_text,
        marking_scheme=marking_scheme,
        extracted_chars=len(text),
    )


class _GeminiMetadataSchema(BaseModel):
    subject: str
    question_number: int = Field(ge=1)
    max_marks: float = Field(gt=0)
    question_text: str
    marking_scheme: str


def infer_metadata_from_upload(
    *,
    raw_bytes: bytes,
    filename: str,
    ext: str,
) -> InferredMetadata:
    """Auto-detect Subject, Question No, Max Marks, Question Text & Scheme from any uploaded file."""
    extracted_text = extract_document_text(raw_bytes, ext)

    # Use Gemini if configured (works for images, scanned PDFs, and long docs)
    tmp_image_path: Path | None = None
    try:
        if ext in {".png", ".jpg", ".jpeg", ".webp"}:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(raw_bytes)
                tmp_image_path = Path(tmp.name)
        elif ext == ".pdf" and len(extracted_text) < 40:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp_image_path = Path(tmp.name)
            _extract_pdf_text_and_preview(raw_bytes, preview_path=tmp_image_path)

        excerpt = extracted_text[:4500]
        prompt = (
            f"Analyze this uploaded student exam paper / assignment file (filename: '{filename}').\n"
            "Infer and extract:\n"
            "1. subject (course code + name if visible, or clean topic/subject from filename/content)\n"
            "2. question_number (integer, default 1)\n"
            "3. max_marks (numeric total marks, default 10 if assignment or 5 if single question)\n"
            "4. question_text (the exam question asked, or if only student answers are present, a clear prompt describing what the student was asked to answer)\n"
            "5. marking_scheme (semicolon-separated criteria whose marks sum to max_marks, e.g. '2 marks: ...; 3 marks: ...').\n"
        )
        if excerpt:
            prompt += f"\nExtracted document text (first 4500 chars):\n\"\"\"\n{excerpt}\n\"\"\""

        res = generate_structured(
            prompt=prompt,
            response_schema=_GeminiMetadataSchema,
            image_path=tmp_image_path,
        )
        return InferredMetadata(
            subject=res.subject.strip(),
            question_number=res.question_number,
            max_marks=res.max_marks,
            question_text=res.question_text.strip(),
            marking_scheme=res.marking_scheme.strip(),
            extracted_chars=len(extracted_text),
        )
    except GeminiUnavailableError:
        pass
    finally:
        if tmp_image_path and tmp_image_path.exists():
            tmp_image_path.unlink(missing_ok=True)

    return _heuristic_metadata(filename, extracted_text)


def process_uploaded_file(
    *,
    raw_bytes: bytes,
    ext: str,
    storage_dir: Path,
    exam_id: str,
    paper_uuid: str,
    subject: str,
    question_number: int,
) -> tuple[str, str, int]:
    """
    Persist uploaded image, PDF, or Word file and return:
    (preview_image_rel_path, extracted_fallback_text, fallback_confidence).
    """
    folder_rel = f"{exam_id}/{paper_uuid}"
    target_dir = storage_dir / folder_rel
    target_dir.mkdir(parents=True, exist_ok=True)

    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        rel_path = f"{folder_rel}/q{question_number}{ext}"
        (storage_dir / rel_path).write_bytes(raw_bytes)
        return rel_path, "", 85

    original_path = target_dir / f"original_q{question_number}{ext}"
    original_path.write_bytes(raw_bytes)
    preview_rel = f"{folder_rel}/q{question_number}.png"
    preview_full = storage_dir / preview_rel

    if ext == ".pdf":
        extracted = _extract_pdf_text_and_preview(raw_bytes, preview_path=preview_full)
        if len(extracted) >= 15:
            return preview_rel, extracted, 96
        return preview_rel, "", 85

    if ext in {".docx", ".doc"}:
        extracted = (
            _extract_docx_text(raw_bytes)
            if ext == ".docx"
            else _extract_legacy_doc_text(raw_bytes)
        )
        render_text = extracted or (
            "[Word document uploaded — no plain-text paragraphs extracted. "
            "Use .docx or add Gemini API key for visual analysis.]"
        )
        render_answer_sheet_image(
            output_path=preview_full,
            paper_uuid=paper_uuid,
            subject=subject,
            question_number=question_number,
            answer_text=render_text,
            overwrite=True,
        )
        return preview_rel, extracted, (96 if extracted else 78)

    raise ValueError(f"Unsupported extension: {ext}")
