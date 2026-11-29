# Paper Marker — Multi-Agent AI Marking System (Module 6.3)

Standalone implementation of **Module 6.3 (Multi-Agent AI Marking)** from the *Paper Marker: Multi-Agent AI Marking and Secure Result Storage System* FYP (Air University Islamabad).

## Architecture & Flow Coverage

Implements **Steps 4 → 5 → 6 (6a → 6b → 6c)** from the end-to-end system flow:
1. **Fetch Pending Segments (Step 4):** Loads anonymized question segments (`UUID`, exam, subject, question, image path) from the database.
2. **OCR Engine (Step 5):** Extracts handwritten text from scanned answer sheets, assigns a confidence score, and automatically flags low-confidence/unreadable sheets for manual review.
3. **Rubric Agent (Step 6a):** Structures the official marking scheme into weighted rubric criteria.
4. **Solution Agent (Step 6b):** Generates an ideal model answer aligned to the rubric criteria.
5. **Evaluation Agent (Step 6c):** Compares the student's OCR response against the rubric and model answer, awards per-criterion and total marks, and generates a detailed justification.
6. **Persist as `PENDING_TEACHER_REVIEW`:** Stores full pipeline outputs and audit logs in SQLite (with an MS SQL Server-compatible schema).

## Quick Start

### 1. Backend (FastAPI + Python)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Optional but recommended: add your free Google AI Studio GEMINI_API_KEY in .env
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite + Tailwind)
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.
