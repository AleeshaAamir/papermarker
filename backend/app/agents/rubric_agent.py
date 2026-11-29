"""Step 6a: Rubric Agent — structures marking schemes into formal rubric criteria."""

import re
from pydantic import BaseModel, Field

from app.agents.gemini_client import GeminiUnavailableError, generate_structured
from app.schemas import CriterionSpec, RubricOutput

_STOPWORDS = {
    "about", "above", "after", "against", "along", "among", "and", "are", "because",
    "between", "both", "brief", "clear", "compare", "comparison", "correctly", "define",
    "definition", "describe", "difference", "differentiate", "discuss", "each", "explain",
    "explanation", "for", "from", "give", "how", "identify", "into", "key", "list", "mark",
    "marks", "mention", "more", "most", "note", "provide", "real", "respect", "role",
    "should", "state", "that", "the", "their", "them", "then", "there", "these", "this",
    "those", "using", "valid", "what", "when", "where", "which", "with", "world", "your",
}


class _GeminiRubricSchema(BaseModel):
    question_summary: str
    total_max_marks: float = Field(gt=0)
    criteria: list[CriterionSpec]


def _extract_keywords(text: str, limit: int = 5) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9\-]{3,}", text.lower())
    seen: list[str] = []
    for tok in tokens:
        if tok not in _STOPWORDS and tok not in seen:
            seen.append(tok)
        if len(seen) >= limit:
            break
    return seen


def _fallback_rubric(question_text: str, max_marks: float, marking_scheme: str) -> RubricOutput:
    raw_parts = [p.strip() for p in re.split(r"[;\n]+", marking_scheme) if p.strip()]
    if not raw_parts:
        raw_parts = [f"{max_marks} marks: Complete and accurate answer addressing the question"]

    parsed: list[CriterionSpec] = []
    explicit_sum = 0.0
    for idx, part in enumerate(raw_parts, start=1):
        match = re.match(r"^\s*(\d+(?:\.\d+)?)\s*marks?\s*[:\-]\s*(.+)$", part, flags=re.IGNORECASE)
        if match:
            weight = float(match.group(1))
            desc = match.group(2).strip()
        else:
            weight = round(max_marks / len(raw_parts), 2)
            desc = part

        explicit_sum += weight
        title = desc.split("(")[0].strip()
        if len(title) > 48:
            title = title[:45].rstrip() + "..."
        parsed.append(
            CriterionSpec(
                id=f"C{idx}",
                title=title,
                description=desc,
                max_marks=weight,
                keywords=_extract_keywords(desc),
            )
        )

    # Normalize weights if parsed total differs from official max_marks
    if explicit_sum > 0 and abs(explicit_sum - max_marks) > 0.01:
        scale = max_marks / explicit_sum
        running = 0.0
        for i, item in enumerate(parsed):
            if i == len(parsed) - 1:
                item.max_marks = round(max(0.25, max_marks - running), 2)
            else:
                item.max_marks = round(item.max_marks * scale, 2)
                running += item.max_marks

    return RubricOutput(
        question_summary=question_text.strip(),
        total_max_marks=max_marks,
        criteria=parsed,
        mode="offline_fallback",
    )


def run_rubric_agent(
    *,
    subject: str,
    question_text: str,
    max_marks: float,
    marking_scheme: str,
    force_fallback: bool = False,
) -> RubricOutput:
    """Step 6a: Parse official marking scheme into a structured RubricObject."""
    if not force_fallback:
        try:
            prompt = (
                f"You are the Rubric Agent in an automated university exam marking pipeline.\n"
                f"Subject: {subject}\n"
                f"Question: {question_text}\n"
                f"Maximum Marks: {max_marks}\n"
                f"Official Marking Scheme: {marking_scheme}\n\n"
                "Decompose this marking scheme into clear, non-overlapping grading criteria "
                "with IDs C1, C2, ... such that the sum of criteria max_marks equals "
                f"{max_marks}. For each criterion include 3-6 concise grading keywords."
            )
            res = generate_structured(
                prompt=prompt,
                response_schema=_GeminiRubricSchema,
            )
            return RubricOutput(
                question_summary=res.question_summary,
                total_max_marks=max_marks,
                criteria=res.criteria,
                mode="gemini",
            )
        except GeminiUnavailableError:
            pass

    return _fallback_rubric(question_text, max_marks, marking_scheme)
