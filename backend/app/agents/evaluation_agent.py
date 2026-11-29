"""Step 6c: Evaluation Agent — compares student OCR answer against rubric & model solution."""

import re
from pydantic import BaseModel, Field

from app.agents.gemini_client import GeminiUnavailableError, generate_structured
from app.schemas import (
    CriterionEvaluation,
    EvaluationOutput,
    RubricOutput,
    SolutionOutput,
)


class _GeminiEvaluationSchema(BaseModel):
    overall_justification: str
    confidence: int = Field(ge=0, le=100)
    criteria_evaluations: list[CriterionEvaluation]


def _round_half(val: float) -> float:
    return round(val * 2.0) / 2.0


def _fallback_evaluate(
    student_text: str,
    rubric: RubricOutput,
) -> EvaluationOutput:
    lower_text = student_text.lower()
    tokens = set(re.findall(r"[a-z0-9\-]+", lower_text))

    evaluations: list[CriterionEvaluation] = []
    met_titles: list[str] = []
    missing_titles: list[str] = []
    partial_titles: list[str] = []

    for c in rubric.criteria:
        keywords = [kw.lower() for kw in c.keywords] if c.keywords else []
        if not keywords:
            keywords = re.findall(r"[a-z0-9]{4,}", c.title.lower())

        matched = [
            kw for kw in keywords
            if kw in lower_text or any(tok.startswith(kw[:5]) for tok in tokens if len(kw) >= 5)
        ]
        ratio = len(matched) / max(1, len(keywords))

        if ratio >= 0.55:
            awarded = c.max_marks
            status = "met"
            met_titles.append(c.title)
            feedback = f"Covered key concepts ({', '.join(matched)})."
        elif ratio >= 0.25:
            awarded = min(c.max_marks, max(0.5, _round_half(c.max_marks * 0.5)))
            status = "partial"
            partial_titles.append(c.title)
            missing_kw = [kw for kw in keywords if kw not in matched][:3]
            feedback = (
                f"Partially addressed ({', '.join(matched)}); missing detail on "
                f"{', '.join(missing_kw) or 'full explanation'}."
            )
        else:
            awarded = 0.0
            status = "missing"
            missing_titles.append(c.title)
            feedback = f"Not sufficiently addressed in student response (expected: {', '.join(keywords[:3])})."

        evaluations.append(
            CriterionEvaluation(
                criterion_id=c.id,
                title=c.title,
                max_marks=c.max_marks,
                marks_awarded=round(awarded, 2),
                status=status,
                feedback=feedback,
            )
        )

    total_marks = round(sum(e.marks_awarded for e in evaluations), 2)
    max_marks = rubric.total_max_marks
    percentage = round((total_marks / max_marks) * 100.0, 1) if max_marks else 0.0

    parts: list[str] = []
    if met_titles:
        parts.append(f"Correctly addressed: {', '.join(met_titles)}.")
    if partial_titles:
        parts.append(f"Partially covered: {', '.join(partial_titles)}.")
    if missing_titles:
        parts.append(f"Missing or insufficient: {', '.join(missing_titles)}.")

    return EvaluationOutput(
        total_marks=total_marks,
        max_marks=max_marks,
        percentage=percentage,
        overall_justification=" ".join(parts) or "Evaluated against rubric criteria.",
        confidence=88,
        criteria_evaluations=evaluations,
        mode="offline_fallback",
    )


def run_evaluation_agent(
    *,
    subject: str,
    question_text: str,
    student_answer: str,
    rubric: RubricOutput,
    solution: SolutionOutput,
    force_fallback: bool = False,
) -> EvaluationOutput:
    """Step 6c: Compare student's answer with ideal solution and assign criterion marks."""
    if not force_fallback:
        try:
            criteria_block = "\n".join(
                f"- {c.id} (Max {c.max_marks}): {c.title} — {c.description}"
                for c in rubric.criteria
            )
            prompt = (
                f"You are the Evaluation Agent in an automated university exam marking system.\n"
                f"Subject: {subject}\n"
                f"Question: {question_text}\n"
                f"Rubric Criteria:\n{criteria_block}\n\n"
                f"Ideal Model Solution:\n{solution.model_answer}\n\n"
                f"Student's OCR Extracted Answer:\n\"\"\"\n{student_answer}\n\"\"\"\n\n"
                "Grade fairly and strictly against each rubric criterion. Use status 'met' when "
                "full marks are earned, 'partial' for partial credit, and 'missing' for 0 marks. "
                "Keep marks_awarded between 0 and each criterion's max_marks (0.5 increments allowed). "
                "Provide concise, evidence-based feedback per criterion and a clear overall_justification."
            )
            res = generate_structured(
                prompt=prompt,
                response_schema=_GeminiEvaluationSchema,
            )

            # Enforce numeric bounds cleanly against the authoritative rubric
            rubric_map = {c.id: c for c in rubric.criteria}
            cleaned: list[CriterionEvaluation] = []
            for item in res.criteria_evaluations:
                spec = rubric_map.get(item.criterion_id)
                cap = spec.max_marks if spec else item.max_marks
                awarded = round(max(0.0, min(cap, item.marks_awarded)), 2)
                cleaned.append(
                    CriterionEvaluation(
                        criterion_id=item.criterion_id,
                        title=spec.title if spec else item.title,
                        max_marks=cap,
                        marks_awarded=awarded,
                        status=item.status,
                        feedback=item.feedback,
                    )
                )

            total = round(sum(c.marks_awarded for c in cleaned), 2)
            max_m = rubric.total_max_marks
            pct = round(min(100.0, (total / max_m) * 100.0), 1) if max_m else 0.0

            return EvaluationOutput(
                total_marks=total,
                max_marks=max_m,
                percentage=pct,
                overall_justification=res.overall_justification,
                confidence=res.confidence,
                criteria_evaluations=cleaned,
                mode="gemini",
            )
        except GeminiUnavailableError:
            pass

    return _fallback_evaluate(student_answer, rubric)
