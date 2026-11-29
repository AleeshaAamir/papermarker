"""Orchestrates Steps 4 -> 5 -> 6a -> 6b -> 6c -> Save Pending Teacher Review."""

import time
from datetime import datetime, timezone
from typing import Optional

from app.agents.evaluation_agent import run_evaluation_agent
from app.agents.ocr_engine import run_ocr
from app.agents.rubric_agent import run_rubric_agent
from app.agents.solution_agent import run_solution_agent
from app.config import settings
from app.database import get_segment_detail, get_segment_raw, save_pipeline_result
from app.schemas import (
    PipelineLogEntry,
    SegmentDetailResponse,
    SegmentStatus,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def execute_marking_pipeline(
    segment_id: int,
    *,
    force_fallback: bool = False,
    ocr_override: Optional[str] = None,
) -> Optional[SegmentDetailResponse]:
    """Run the complete end-to-end AI marking pipeline for one pending question segment."""
    row = get_segment_raw(segment_id)
    if not row:
        return None

    pipeline_start = time.perf_counter()
    logs: list[PipelineLogEntry] = []

    # Step 4: Fetch pending segment from DB
    t0 = time.perf_counter()
    image_full_path = settings.resolved_storage_dir / row["image_path"]
    logs.append(
        PipelineLogEntry(
            step_code="STEP_4",
            step_name="Fetch Pending Segment",
            status="completed",
            message=f"Loaded anonymized segment {row['paper_uuid']} ({row['subject']} Q{row['question_number']}).",
            duration_ms=max(1, int((time.perf_counter() - t0) * 1000)),
            created_at=_now_iso(),
        )
    )

    # Step 5: OCR Engine
    t1 = time.perf_counter()
    ocr = run_ocr(
        image_path=image_full_path,
        fallback_text=row["fallback_ocr_text"],
        fallback_confidence=row["fallback_ocr_confidence"],
        force_fallback=force_fallback,
        ocr_override=ocr_override,
    )
    ocr_ms = max(1, int((time.perf_counter() - t1) * 1000))

    if not ocr.is_readable:
        logs.append(
            PipelineLogEntry(
                step_code="STEP_5",
                step_name="OCR Engine",
                status="warning",
                message=(
                    f"OCR confidence {ocr.confidence}% is below {settings.ocr_confidence_threshold}% "
                    "threshold. Flagged for manual human review."
                ),
                duration_ms=ocr_ms,
                created_at=_now_iso(),
            )
        )
        total_ms = max(1, int((time.perf_counter() - pipeline_start) * 1000))
        save_pipeline_result(
            segment_id=segment_id,
            new_status=SegmentStatus.MANUAL_REVIEW_REQUIRED,
            ocr=ocr,
            rubric=None,
            solution=None,
            evaluation=None,
            execution_mode=ocr.mode,
            duration_ms=total_ms,
            logs=logs,
        )
        return get_segment_detail(segment_id)

    logs.append(
        PipelineLogEntry(
            step_code="STEP_5",
            step_name="OCR Engine",
            status="completed",
            message=f"Transcribed {len(ocr.extracted_text)} chars at {ocr.confidence}% confidence ({ocr.mode}).",
            duration_ms=ocr_ms,
            created_at=_now_iso(),
        )
    )

    # Step 6a: Rubric Agent
    t2 = time.perf_counter()
    rubric = run_rubric_agent(
        subject=row["subject"],
        question_text=row["question_text"],
        max_marks=row["max_marks"],
        marking_scheme=row["marking_scheme"],
        force_fallback=force_fallback,
    )
    logs.append(
        PipelineLogEntry(
            step_code="STEP_6A",
            step_name="Rubric Agent",
            status="completed",
            message=f"Structured {len(rubric.criteria)} grading criteria totaling {rubric.total_max_marks} marks ({rubric.mode}).",
            duration_ms=max(1, int((time.perf_counter() - t2) * 1000)),
            created_at=_now_iso(),
        )
    )

    # Step 6b: Solution Agent
    t3 = time.perf_counter()
    solution = run_solution_agent(
        subject=row["subject"],
        question_text=row["question_text"],
        rubric=rubric,
        force_fallback=force_fallback,
    )
    logs.append(
        PipelineLogEntry(
            step_code="STEP_6B",
            step_name="Solution Agent",
            status="completed",
            message=f"Generated ideal model answer covering {len(solution.key_points)} key points ({solution.mode}).",
            duration_ms=max(1, int((time.perf_counter() - t3) * 1000)),
            created_at=_now_iso(),
        )
    )

    # Step 6c: Evaluation Agent
    t4 = time.perf_counter()
    evaluation = run_evaluation_agent(
        subject=row["subject"],
        question_text=row["question_text"],
        student_answer=ocr.extracted_text,
        rubric=rubric,
        solution=solution,
        force_fallback=force_fallback,
    )
    logs.append(
        PipelineLogEntry(
            step_code="STEP_6C",
            step_name="Evaluation Agent",
            status="completed",
            message=f"Awarded {evaluation.total_marks}/{evaluation.max_marks} marks ({evaluation.percentage}%) ({evaluation.mode}).",
            duration_ms=max(1, int((time.perf_counter() - t4) * 1000)),
            created_at=_now_iso(),
        )
    )

    # Save Pending Teacher Review
    total_ms = max(1, int((time.perf_counter() - pipeline_start) * 1000))
    modes = {ocr.mode, rubric.mode, solution.mode, evaluation.mode}
    exec_mode = "gemini" if "gemini" in modes else "offline_fallback"

    logs.append(
        PipelineLogEntry(
            step_code="SAVE_DB",
            step_name="Save Pending Review",
            status="completed",
            message="Persisted AI marks & justifications with status PENDING_TEACHER_REVIEW (hidden from students).",
            duration_ms=1,
            created_at=_now_iso(),
        )
    )

    save_pipeline_result(
        segment_id=segment_id,
        new_status=SegmentStatus.PENDING_TEACHER_REVIEW,
        ocr=ocr,
        rubric=rubric,
        solution=solution,
        evaluation=evaluation,
        execution_mode=exec_mode,
        duration_ms=total_ms,
        logs=logs,
    )
    return get_segment_detail(segment_id)
