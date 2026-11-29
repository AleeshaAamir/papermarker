"""FastAPI entrypoint for the Paper Marker Multi-Agent AI Marking module."""

import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents.gemini_client import is_gemini_configured
from app.agents.pipeline import execute_marking_pipeline
from app.config import settings
from app.database import (
    create_segment,
    get_segment_detail,
    init_db,
    list_segments,
    reset_segment,
)
from app.document_processor import (
    ALLOWED_EXTENSIONS,
    InferredMetadata,
    infer_metadata_from_upload,
    process_uploaded_file,
)
from app.schemas import (
    ApiKeyUpdateRequest,
    EvaluateRequest,
    SegmentDetailResponse,
    SegmentStatus,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.resolved_storage_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title="Paper Marker — Multi-Agent AI Marking API",
    version="1.0.0",
    description="Module 6.3: OCR + Rubric Agent + Solution Agent + Evaluation Agent.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings.resolved_storage_dir.mkdir(parents=True, exist_ok=True)
app.mount(
    "/storage",
    StaticFiles(directory=str(settings.resolved_storage_dir)),
    name="storage",
)


@app.get("/api/health")
def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "gemini_configured": is_gemini_configured(),
        "gemini_model": settings.gemini_model,
        "ocr_confidence_threshold": settings.ocr_confidence_threshold,
        "active_mode": "Gemini Live AI" if is_gemini_configured() else "Offline Demo Fallback",
    }


@app.post("/api/settings/api-key")
def update_api_key(payload: ApiKeyUpdateRequest) -> dict[str, object]:
    """Update Gemini API key in memory for quick live demo configuration."""
    settings.gemini_api_key = payload.gemini_api_key.strip()
    return {
        "gemini_configured": is_gemini_configured(),
        "active_mode": "Gemini Live AI" if is_gemini_configured() else "Offline Demo Fallback",
    }


@app.get("/api/segments")
def get_segments(status: Optional[str] = None) -> dict[str, object]:
    all_segments = list_segments()
    filtered = (
        [s for s in all_segments if s.status.value == status]
        if status and status != "ALL"
        else all_segments
    )
    stats = {
        "total": len(all_segments),
        "pending_ai": sum(1 for s in all_segments if s.status == SegmentStatus.PENDING_AI),
        "pending_teacher_review": sum(
            1 for s in all_segments if s.status == SegmentStatus.PENDING_TEACHER_REVIEW
        ),
        "manual_review_required": sum(
            1 for s in all_segments if s.status == SegmentStatus.MANUAL_REVIEW_REQUIRED
        ),
    }
    return {"stats": stats, "segments": [s.model_dump() for s in filtered]}


@app.get("/api/segments/{segment_id}", response_model=SegmentDetailResponse)
def get_segment(segment_id: int) -> SegmentDetailResponse:
    detail = get_segment_detail(segment_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Question segment not found.")
    return detail


@app.post("/api/segments/analyze-file", response_model=InferredMetadata)
async def analyze_uploaded_file(file: UploadFile = File(...)) -> InferredMetadata:
    """Auto-detect Subject, Question No., Max Marks, Question Text & Marking Scheme from a file."""
    ext = Path(file.filename or "sheet.png").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )
    raw_bytes = await file.read()
    try:
        return infer_metadata_from_upload(
            raw_bytes=raw_bytes,
            filename=file.filename or "sheet",
            ext=ext,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not inspect uploaded {ext} file: {exc}",
        ) from exc


@app.post("/api/segments/upload", response_model=SegmentDetailResponse)
async def upload_segment(
    file: UploadFile = File(...),
    subject: str = Form(""),
    question_number: Optional[int] = Form(None),
    question_text: str = Form(""),
    max_marks: Optional[float] = Form(None),
    marking_scheme: str = Form(""),
    exam_id: str = Form("EXAM-2026-FALL"),
    exam_name: str = Form("Final Examination Fall 2026"),
    deadline: str = Form("2026-12-05"),
) -> SegmentDetailResponse:
    ext = Path(file.filename or "sheet.png").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    paper_uuid = f"{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:4].upper()}"
    raw_bytes = await file.read()

    # Auto-fill any missing fields so boards/teachers can upload long papers with one click
    if not (subject.strip() and question_text.strip() and marking_scheme.strip() and max_marks):
        inferred = infer_metadata_from_upload(
            raw_bytes=raw_bytes,
            filename=file.filename or "sheet",
            ext=ext,
        )
        resolved_subject = subject.strip() or inferred.subject
        resolved_q_num = question_number if question_number and question_number > 0 else inferred.question_number
        resolved_marks = max_marks if max_marks and max_marks > 0 else inferred.max_marks
        resolved_q_text = question_text.strip() or inferred.question_text
        resolved_scheme = marking_scheme.strip() or inferred.marking_scheme
    else:
        resolved_subject = subject.strip()
        resolved_q_num = question_number or 1
        resolved_marks = max_marks
        resolved_q_text = question_text.strip()
        resolved_scheme = marking_scheme.strip()

    try:
        preview_rel_path, fallback_text, fallback_conf = process_uploaded_file(
            raw_bytes=raw_bytes,
            ext=ext,
            storage_dir=settings.resolved_storage_dir,
            exam_id=exam_id.strip(),
            paper_uuid=paper_uuid,
            subject=resolved_subject,
            question_number=resolved_q_num,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to process uploaded {ext} file: {exc}",
        ) from exc

    return create_segment(
        paper_uuid=paper_uuid,
        exam_id=exam_id.strip(),
        exam_name=exam_name.strip(),
        subject=resolved_subject,
        question_number=resolved_q_num,
        question_text=resolved_q_text,
        max_marks=resolved_marks,
        marking_scheme=resolved_scheme,
        image_path=preview_rel_path,
        deadline=deadline.strip(),
        fallback_ocr_text=fallback_text,
        fallback_ocr_confidence=fallback_conf,
    )


@app.post("/api/segments/{segment_id}/evaluate", response_model=SegmentDetailResponse)
def evaluate_segment(
    segment_id: int,
    payload: EvaluateRequest | None = None,
) -> SegmentDetailResponse:
    req = payload or EvaluateRequest()
    result = execute_marking_pipeline(
        segment_id,
        force_fallback=req.force_fallback,
        ocr_override=req.ocr_override,
    )
    if not result:
        raise HTTPException(status_code=404, detail="Question segment not found.")
    return result


@app.post("/api/segments/{segment_id}/reset", response_model=SegmentDetailResponse)
def reset_segment_status(segment_id: int) -> SegmentDetailResponse:
    if not reset_segment(segment_id):
        raise HTTPException(status_code=404, detail="Question segment not found.")
    detail = get_segment_detail(segment_id)
    assert detail is not None
    return detail


FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if (FRONTEND_DIST / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=str(FRONTEND_DIST / "assets")),
        name="frontend-assets",
    )


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend_spa(full_path: str):
    """Serve built React app on the same port as the API for single-URL sharing."""
    if full_path.startswith(("api/", "storage/")):
        raise HTTPException(status_code=404, detail="Not found.")
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    raise HTTPException(
        status_code=404,
        detail="Frontend build not found. Run 'npm run build' in frontend/ or open Vite on port 5173.",
    )
