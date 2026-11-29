"""End-to-end verification tests for Module 6.3 Multi-Agent AI Marking API."""

from io import BytesIO
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.main import app


def run_tests() -> None:
    with TestClient(app) as client:
        # 1. Health check & single-port SPA frontend serving
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "ok"

        r_ui = client.get("/")
        assert r_ui.status_code == 200, r_ui.text
        assert "Paper Marker" in r_ui.text

        # 2. Seeded segments check
        r = client.get("/api/segments")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["stats"]["total"] >= 5
        segments = data["segments"]

        # Verify generated PNG image files exist and are served
        first = segments[0]
        img_res = client.get(first["image_url"])
        assert img_res.status_code == 200, f"Image missing at {first['image_url']}"

        # 3. Evaluate a readable segment (ID 1)
        r = client.post(f"/api/segments/{first['id']}/evaluate", json={"force_fallback": True})
        assert r.status_code == 200, r.text
        detail = r.json()
        assert detail["segment"]["status"] == "PENDING_TEACHER_REVIEW"
        assert detail["ocr"]["is_readable"] is True
        assert len(detail["rubric"]["criteria"]) >= 3
        assert detail["solution"]["model_answer"]
        assert detail["evaluation"]["total_marks"] > 0
        assert len(detail["logs"]) == 6

        # 4. Evaluate the smudged segment (UUID 9C3B-11D7) -> MANUAL_REVIEW_REQUIRED
        smudged = next(s for s in segments if s["paper_uuid"] == "9C3B-11D7")
        r = client.post(f"/api/segments/{smudged['id']}/evaluate", json={"force_fallback": True})
        assert r.status_code == 200, r.text
        sm_detail = r.json()
        assert sm_detail["segment"]["status"] == "MANUAL_REVIEW_REQUIRED"
        assert sm_detail["ocr"]["is_readable"] is False
        assert sm_detail["evaluation"] is None

        # 5. Reset flow
        r = client.post(f"/api/segments/{first['id']}/reset")
        assert r.status_code == 200, r.text
        assert r.json()["segment"]["status"] == "PENDING_AI"
        assert r.json()["evaluation"] is None

        # 6. Upload new segment & evaluate with custom OCR override
        buf = BytesIO()
        Image.new("RGB", (300, 120), (245, 245, 240)).save(buf, format="PNG")
        buf.seek(0)
        r = client.post(
            "/api/segments/upload",
            files={"file": ("test_sheet.png", buf, "image/png")},
            data={
                "subject": "CS-402 Operating Systems",
                "question_number": "4",
                "question_text": "What is a deadlock?",
                "max_marks": "4",
                "marking_scheme": "2 marks: Definition of deadlock; 2 marks: Mutual exclusion and circular wait.",
            },
        )
        assert r.status_code == 200, r.text
        uploaded_id = r.json()["segment"]["id"]

        r = client.post(
            f"/api/segments/{uploaded_id}/evaluate",
            json={
                "force_fallback": True,
                "ocr_override": "Deadlock occurs when processes wait forever due to mutual exclusion and circular wait.",
            },
        )
        assert r.status_code == 200, r.text
        up_eval = r.json()
        assert up_eval["segment"]["status"] == "PENDING_TEACHER_REVIEW"
        assert up_eval["evaluation"]["total_marks"] > 0

        # Cleanup uploaded test segment & reset smudged so demo DB stays pristine
        client.post(f"/api/segments/{smudged['id']}/reset")

        # 7. Analyze-file auto-fill + zero-manual-typing PDF upload + DOCX upload
        import docx as python_docx
        import pymupdf

        pdf_doc = pymupdf.open()
        page = pdf_doc.new_page()
        page.insert_text(
            (72, 72),
            "Course: CS-402 Operating Systems\nTotal Marks: 10\nQ2. Explain virtual memory and paging.\nVirtual memory separates logical memory from physical memory using paging and page tables.",
        )
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()

        # Test /analyze-file auto-fill
        r = client.post(
            "/api/segments/analyze-file",
            files={"file": ("full_stack_assign_01.pdf", BytesIO(pdf_bytes), "application/pdf")},
        )
        assert r.status_code == 200, r.text
        inferred = r.json()
        assert inferred["question_number"] == 2
        assert inferred["max_marks"] == 10.0
        assert inferred["question_text"]
        assert inferred["marking_scheme"]

        # Test /upload with ZERO manual fields filled in
        r = client.post(
            "/api/segments/upload",
            files={"file": ("full_stack_assign_01.pdf", BytesIO(pdf_bytes), "application/pdf")},
            data={},
        )
        assert r.status_code == 200, r.text
        pdf_id = r.json()["segment"]["id"]
        assert r.json()["segment"]["question_text"]
        assert r.json()["segment"]["marking_scheme"]
        r = client.post(f"/api/segments/{pdf_id}/evaluate", json={"force_fallback": True})
        assert r.status_code == 200, r.text
        assert r.json()["segment"]["status"] == "PENDING_TEACHER_REVIEW"
        assert "paging" in r.json()["ocr"]["extracted_text"].lower()

        word_doc = python_docx.Document()
        word_doc.add_paragraph("Mutex provides mutual exclusion using binary locking ownership.")
        word_buf = BytesIO()
        word_doc.save(word_buf)
        word_buf.seek(0)

        r = client.post(
            "/api/segments/upload",
            files={
                "file": (
                    "answer.docx",
                    word_buf,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={
                "subject": "CS-402 Operating Systems",
                "question_number": "6",
                "question_text": "What is a mutex?",
                "max_marks": "2",
                "marking_scheme": "2 marks: Mutual exclusion via locking ownership.",
            },
        )
        assert r.status_code == 200, r.text
        docx_id = r.json()["segment"]["id"]
        r = client.post(f"/api/segments/{docx_id}/evaluate", json={"force_fallback": True})
        assert r.status_code == 200, r.text
        assert r.json()["segment"]["status"] == "PENDING_TEACHER_REVIEW"
        assert "mutex" in r.json()["ocr"]["extracted_text"].lower()

        from app.database import get_conn
        with get_conn() as conn:
            conn.execute(
                "DELETE FROM question_segments WHERE id IN (?, ?, ?)",
                (uploaded_id, pdf_id, docx_id),
            )

    print("ALL_BACKEND_TESTS_PASSED")


if __name__ == "__main__":
    print(f"Running tests against DB: {settings.resolved_db_path}")
    run_tests()
