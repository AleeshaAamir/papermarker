"""Step 6b: Solution Agent — generates an ideal model answer aligned to the rubric."""

from pydantic import BaseModel

from app.agents.gemini_client import GeminiUnavailableError, generate_structured
from app.schemas import CriterionSolution, RubricOutput, SolutionOutput


class _GeminiSolutionSchema(BaseModel):
    model_answer: str
    key_points: list[str]
    criterion_solutions: list[CriterionSolution]


def _fallback_solution(question_text: str, rubric: RubricOutput) -> SolutionOutput:
    criterion_solutions = [
        CriterionSolution(
            criterion_id=c.id,
            expected_answer=(
                f"{c.description} (Key concepts expected: {', '.join(c.keywords) or c.title})."
            ),
        )
        for c in rubric.criteria
    ]
    key_points = [f"[{c.id} · {c.max_marks}m] {c.description}" for c in rubric.criteria]
    model_answer = (
        f"Ideal Model Solution for '{question_text}': "
        + " ".join(
            f"({c.id}) {c.description}." for c in rubric.criteria
        )
    )
    return SolutionOutput(
        model_answer=model_answer,
        key_points=key_points,
        criterion_solutions=criterion_solutions,
        mode="offline_fallback",
    )


def run_solution_agent(
    *,
    subject: str,
    question_text: str,
    rubric: RubricOutput,
    force_fallback: bool = False,
) -> SolutionOutput:
    """Step 6b: Generate an ideal model answer strictly satisfying each rubric criterion."""
    if not force_fallback:
        try:
            criteria_lines = "\n".join(
                f"- {c.id} ({c.max_marks} marks): {c.title} — {c.description}"
                for c in rubric.criteria
            )
            prompt = (
                f"You are the Solution Agent in an automated university exam marking pipeline.\n"
                f"Subject: {subject}\n"
                f"Question: {question_text}\n"
                f"Rubric Criteria:\n{criteria_lines}\n\n"
                "Generate an accurate, concise academic model answer that earns 100% of the "
                "marks, list the essential key_points, and provide criterion_solutions mapped "
                "to each criterion_id."
            )
            res = generate_structured(
                prompt=prompt,
                response_schema=_GeminiSolutionSchema,
            )
            return SolutionOutput(
                model_answer=res.model_answer,
                key_points=res.key_points,
                criterion_solutions=res.criterion_solutions,
                mode="gemini",
            )
        except GeminiUnavailableError:
            pass

    return _fallback_solution(question_text, rubric)
