"""SQLite persistence layer structured to mirror the MS SQL Server schema."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from app.config import settings
from app.sample_generator import render_answer_sheet_image
from app.schemas import (
    EvaluationOutput,
    OCROutput,
    PipelineLogEntry,
    RubricOutput,
    SegmentDetailResponse,
    SegmentStatus,
    SegmentSummary,
    SolutionOutput,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    db_path = settings.resolved_db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create tables if missing and seed realistic FYP demo segments."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS question_segments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_uuid TEXT NOT NULL,
                exam_id TEXT NOT NULL,
                exam_name TEXT NOT NULL,
                subject TEXT NOT NULL,
                question_number INTEGER NOT NULL,
                question_text TEXT NOT NULL,
                max_marks REAL NOT NULL,
                marking_scheme TEXT NOT NULL,
                image_path TEXT NOT NULL,
                fallback_ocr_text TEXT DEFAULT '',
                fallback_ocr_confidence INTEGER DEFAULT 92,
                status TEXT NOT NULL DEFAULT 'PENDING_AI',
                deadline TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ai_evaluations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                segment_id INTEGER NOT NULL REFERENCES question_segments(id) ON DELETE CASCADE,
                ocr_text TEXT NOT NULL,
                ocr_confidence INTEGER NOT NULL,
                ocr_readable INTEGER NOT NULL,
                ocr_flags_json TEXT NOT NULL,
                rubric_json TEXT NOT NULL,
                solution_json TEXT NOT NULL,
                evaluation_json TEXT NOT NULL,
                ai_suggested_marks REAL NOT NULL,
                ai_justification TEXT NOT NULL,
                execution_mode TEXT NOT NULL,
                duration_ms INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pipeline_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                segment_id INTEGER NOT NULL REFERENCES question_segments(id) ON DELETE CASCADE,
                step_code TEXT NOT NULL,
                step_name TEXT NOT NULL,
                status TEXT NOT NULL,
                message TEXT NOT NULL,
                duration_ms INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

        count = conn.execute("SELECT COUNT(*) FROM question_segments").fetchone()[0]
        if count == 0:
            _seed_demo_segments(conn)


def _seed_demo_segments(conn: sqlite3.Connection) -> None:
    now = _utc_now()
    samples = [
        {
            "paper_uuid": "A3F9-7B2C",
            "exam_id": "EXAM-2026-FALL",
            "exam_name": "Final Examination Fall 2026",
            "subject": "CS-402 Operating Systems",
            "question_number": 1,
            "question_text": "Define Blockchain and explain its key properties with real-world examples. (Max 5 marks)",
            "max_marks": 5.0,
            "marking_scheme": (
                "1 mark: Clear definition of Blockchain as a distributed ledger; "
                "1 mark: Explain immutability using cryptographic hashes; "
                "1 mark: Explain distributed/decentralized nature; "
                "1 mark: Explain consensus mechanism (PoW/PoS); "
                "1 mark: Provide a valid real-world example."
            ),
            "answer_text": (
                "A blockchain is a distributed ledger technology that maintains a continuously "
                "growing list of records called blocks. Each block contains a cryptographic hash "
                "of the previous block, a timestamp, and transaction data. Because every block "
                "links to the previous hash, recorded data is immutable and cannot be altered "
                "retroactively without changing all subsequent blocks across the distributed network."
            ),
            "fallback_conf": 94,
            "smudged": False,
            "deadline": "2026-12-05",
        },
        {
            "paper_uuid": "7B2C-4E1A",
            "exam_id": "EXAM-2026-FALL",
            "exam_name": "Final Examination Fall 2026",
            "subject": "CS-402 Operating Systems",
            "question_number": 2,
            "question_text": "Compare FCFS and Round Robin CPU scheduling algorithms with respect to turnaround time, starvation, and preemption. (Max 5 marks)",
            "max_marks": 5.0,
            "marking_scheme": (
                "1.5 marks: Explain FCFS (non-preemptive, convoy effect, no starvation); "
                "2 marks: Explain Round Robin (preemptive, fixed time quantum, fair response time); "
                "1.5 marks: Direct comparison of turnaround time, context switching overhead, and starvation."
            ),
            "answer_text": (
                "FCFS (First Come First Served) is a non-preemptive scheduling algorithm where "
                "processes execute in arrival order. It has no starvation, but suffers from the "
                "convoy effect when a long CPU burst delays shorter jobs, increasing average waiting "
                "and turnaround time. Round Robin is preemptive and gives each ready process a fixed "
                "time quantum in cyclic order. It provides good response time and prevents starvation, "
                "though too small a quantum causes high context switching overhead."
            ),
            "fallback_conf": 91,
            "smudged": False,
            "deadline": "2026-12-05",
        },
        {
            "paper_uuid": "D1E8-9A04",
            "exam_id": "EXAM-2026-FALL",
            "exam_name": "Final Examination Fall 2026",
            "subject": "CS-315 Database Systems",
            "question_number": 1,
            "question_text": "What is Database Normalization? Explain 1NF, 2NF, and 3NF with brief examples. (Max 6 marks)",
            "max_marks": 6.0,
            "marking_scheme": (
                "1.5 marks: Purpose of normalization (reduce redundancy & update anomalies); "
                "1.5 marks: 1NF (atomic values, no repeating groups); "
                "1.5 marks: 2NF (in 1NF + no partial dependency on composite key); "
                "1.5 marks: 3NF (in 2NF + no transitive dependency)."
            ),
            "answer_text": (
                "Database normalization organizes tables to reduce data redundancy and prevent "
                "insert, update, and delete anomalies. In First Normal Form (1NF), every column "
                "must hold atomic values with no repeating groups. Second Normal Form (2NF) "
                "requires 1NF plus all non-key attributes must be fully functionally dependent on "
                "the entire primary key, removing partial dependencies. Third Normal Form (3NF) "
                "removes transitive dependencies between non-key attributes."
            ),
            "fallback_conf": 93,
            "smudged": False,
            "deadline": "2026-12-06",
        },
        {
            "paper_uuid": "F3A1-88C2",
            "exam_id": "EXAM-2026-FALL",
            "exam_name": "Final Examination Fall 2026",
            "subject": "CS-405 Computer Networks",
            "question_number": 3,
            "question_text": "Differentiate between TCP and UDP protocols. Mention reliability, connection setup, header overhead, and use cases. (Max 5 marks)",
            "max_marks": 5.0,
            "marking_scheme": (
                "1.5 marks: Connection-oriented 3-way handshake vs connectionless; "
                "1.5 marks: Reliability, ordering, acknowledgments vs best-effort delivery; "
                "1 mark: Header size & speed/overhead comparison; "
                "1 mark: Real-world use cases (HTTP/FTP vs DNS/streaming)."
            ),
            "answer_text": (
                "TCP is connection-oriented and uses a three-way handshake, providing reliable "
                "ordered delivery with acknowledgments. UDP is connectionless and faster with "
                "lower header overhead, used in video streaming and online gaming."
            ),
            "fallback_conf": 89,
            "smudged": False,
            "deadline": "2026-12-06",
        },
        {
            "paper_uuid": "9C3B-11D7",
            "exam_id": "EXAM-2026-FALL",
            "exam_name": "Final Examination Fall 2026",
            "subject": "CS-410 Algorithms",
            "question_number": 2,
            "question_text": "Explain Dijkstra's shortest path algorithm and state why it fails with negative edge weights. (Max 5 marks)",
            "max_marks": 5.0,
            "marking_scheme": (
                "2 marks: Greedy relaxation strategy using priority queue; "
                "1.5 marks: Time complexity O((V+E) log V); "
                "1.5 marks: Why negative edges break greedy finality."
            ),
            "answer_text": (
                "[Illegible heavily smudged handwriting ... graph ... negative ...]"
            ),
            "fallback_conf": 38,
            "smudged": True,
            "deadline": "2026-12-07",
        },
    ]

    for sample in samples:
        rel_path = f"{sample['exam_id']}/{sample['paper_uuid']}/q{sample['question_number']}.png"
        full_path = settings.resolved_storage_dir / rel_path
        render_answer_sheet_image(
            output_path=full_path,
            paper_uuid=sample["paper_uuid"],
            subject=sample["subject"],
            question_number=sample["question_number"],
            answer_text=sample["answer_text"],
            smudged=sample["smudged"],
        )

        conn.execute(
            """
            INSERT INTO question_segments (
                paper_uuid, exam_id, exam_name, subject, question_number,
                question_text, max_marks, marking_scheme, image_path,
                fallback_ocr_text, fallback_ocr_confidence, status, deadline,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sample["paper_uuid"],
                sample["exam_id"],
                sample["exam_name"],
                sample["subject"],
                sample["question_number"],
                sample["question_text"],
                sample["max_marks"],
                sample["marking_scheme"],
                rel_path,
                sample["answer_text"],
                sample["fallback_conf"],
                SegmentStatus.PENDING_AI.value,
                sample["deadline"],
                now,
                now,
            ),
        )


def _row_to_summary(row: sqlite3.Row) -> SegmentSummary:
    image_rel = row["image_path"].replace("\\", "/")
    return SegmentSummary(
        id=row["id"],
        paper_uuid=row["paper_uuid"],
        exam_id=row["exam_id"],
        exam_name=row["exam_name"],
        subject=row["subject"],
        question_number=row["question_number"],
        question_text=row["question_text"],
        max_marks=row["max_marks"],
        marking_scheme=row["marking_scheme"],
        image_path=image_rel,
        image_url=f"/storage/{image_rel}",
        status=SegmentStatus(row["status"]),
        deadline=row["deadline"],
        ai_suggested_marks=row["ai_suggested_marks"],
        ocr_confidence=row["ocr_confidence"],
        execution_mode=row["execution_mode"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_segments(status_filter: Optional[str] = None) -> list[SegmentSummary]:
    query = """
        SELECT qs.*,
               ae.ai_suggested_marks,
               ae.ocr_confidence,
               ae.execution_mode
        FROM question_segments qs
        LEFT JOIN ai_evaluations ae
          ON ae.id = (
              SELECT id FROM ai_evaluations
              WHERE segment_id = qs.id
              ORDER BY id DESC LIMIT 1
          )
    """
    params: list[str] = []
    if status_filter and status_filter != "ALL":
        query += " WHERE qs.status = ?"
        params.append(status_filter)
    query += " ORDER BY qs.id ASC"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_summary(r) for r in rows]


def get_segment_raw(segment_id: int) -> Optional[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM question_segments WHERE id = ?",
            (segment_id,),
        ).fetchone()


def get_segment_detail(segment_id: int) -> Optional[SegmentDetailResponse]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT qs.*,
                   ae.ai_suggested_marks,
                   ae.ocr_confidence,
                   ae.execution_mode
            FROM question_segments qs
            LEFT JOIN ai_evaluations ae
              ON ae.id = (
                  SELECT id FROM ai_evaluations
                  WHERE segment_id = qs.id
                  ORDER BY id DESC LIMIT 1
              )
            WHERE qs.id = ?
            """,
            (segment_id,),
        ).fetchone()
        if not row:
            return None

        eval_row = conn.execute(
            """
            SELECT * FROM ai_evaluations
            WHERE segment_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (segment_id,),
        ).fetchone()

        log_rows = conn.execute(
            """
            SELECT step_code, step_name, status, message, duration_ms, created_at
            FROM pipeline_logs
            WHERE segment_id = ?
            ORDER BY id ASC
            """,
            (segment_id,),
        ).fetchall()

    summary = _row_to_summary(row)
    ocr = rubric = solution = evaluation = None
    duration_ms = None

    if eval_row:
        duration_ms = eval_row["duration_ms"]
        ocr = OCROutput(
            extracted_text=eval_row["ocr_text"],
            confidence=eval_row["ocr_confidence"],
            is_readable=bool(eval_row["ocr_readable"]),
            flags=json.loads(eval_row["ocr_flags_json"]),
            mode=eval_row["execution_mode"],
        )
        rubric_data = json.loads(eval_row["rubric_json"])
        if rubric_data:
            rubric = RubricOutput(**rubric_data)
        solution_data = json.loads(eval_row["solution_json"])
        if solution_data:
            solution = SolutionOutput(**solution_data)
        eval_data = json.loads(eval_row["evaluation_json"])
        if eval_data:
            evaluation = EvaluationOutput(**eval_data)

    logs = [
        PipelineLogEntry(
            step_code=lr["step_code"],
            step_name=lr["step_name"],
            status=lr["status"],
            message=lr["message"],
            duration_ms=lr["duration_ms"],
            created_at=lr["created_at"],
        )
        for lr in log_rows
    ]

    return SegmentDetailResponse(
        segment=summary,
        ocr=ocr,
        rubric=rubric,
        solution=solution,
        evaluation=evaluation,
        logs=logs,
        duration_ms=duration_ms,
    )


def create_segment(
    *,
    paper_uuid: str,
    exam_id: str,
    exam_name: str,
    subject: str,
    question_number: int,
    question_text: str,
    max_marks: float,
    marking_scheme: str,
    image_path: str,
    deadline: str,
    fallback_ocr_text: str = "",
    fallback_ocr_confidence: int = 85,
) -> SegmentDetailResponse:
    now = _utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO question_segments (
                paper_uuid, exam_id, exam_name, subject, question_number,
                question_text, max_marks, marking_scheme, image_path,
                fallback_ocr_text, fallback_ocr_confidence, status, deadline,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                paper_uuid,
                exam_id,
                exam_name,
                subject,
                question_number,
                question_text,
                max_marks,
                marking_scheme,
                image_path,
                fallback_ocr_text,
                fallback_ocr_confidence,
                SegmentStatus.PENDING_AI.value,
                deadline,
                now,
                now,
            ),
        )
        new_id = int(cur.lastrowid)
    detail = get_segment_detail(new_id)
    assert detail is not None
    return detail


def save_pipeline_result(
    *,
    segment_id: int,
    new_status: SegmentStatus,
    ocr: OCROutput,
    rubric: Optional[RubricOutput],
    solution: Optional[SolutionOutput],
    evaluation: Optional[EvaluationOutput],
    execution_mode: str,
    duration_ms: int,
    logs: list[PipelineLogEntry],
) -> None:
    now = _utc_now()
    ai_marks = evaluation.total_marks if evaluation else 0.0
    ai_just = (
        evaluation.overall_justification
        if evaluation
        else "Flagged for manual review due to low OCR legibility."
    )

    with get_conn() as conn:
        conn.execute(
            """
            UPDATE question_segments
            SET status = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status.value, now, segment_id),
        )
        conn.execute(
            """
            INSERT INTO ai_evaluations (
                segment_id, ocr_text, ocr_confidence, ocr_readable,
                ocr_flags_json, rubric_json, solution_json, evaluation_json,
                ai_suggested_marks, ai_justification, execution_mode,
                duration_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                segment_id,
                ocr.extracted_text,
                ocr.confidence,
                1 if ocr.is_readable else 0,
                json.dumps(ocr.flags),
                json.dumps(rubric.model_dump() if rubric else {}),
                json.dumps(solution.model_dump() if solution else {}),
                json.dumps(evaluation.model_dump() if evaluation else {}),
                ai_marks,
                ai_just,
                execution_mode,
                duration_ms,
                now,
            ),
        )
        conn.execute("DELETE FROM pipeline_logs WHERE segment_id = ?", (segment_id,))
        conn.executemany(
            """
            INSERT INTO pipeline_logs (
                segment_id, step_code, step_name, status, message, duration_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    segment_id,
                    entry.step_code,
                    entry.step_name,
                    entry.status,
                    entry.message,
                    entry.duration_ms,
                    entry.created_at,
                )
                for entry in logs
            ],
        )


def reset_segment(segment_id: int) -> bool:
    now = _utc_now()
    with get_conn() as conn:
        exists = conn.execute(
            "SELECT id FROM question_segments WHERE id = ?", (segment_id,)
        ).fetchone()
        if not exists:
            return False
        conn.execute("DELETE FROM ai_evaluations WHERE segment_id = ?", (segment_id,))
        conn.execute("DELETE FROM pipeline_logs WHERE segment_id = ?", (segment_id,))
        conn.execute(
            "UPDATE question_segments SET status = ?, updated_at = ? WHERE id = ?",
            (SegmentStatus.PENDING_AI.value, now, segment_id),
        )
    return True
