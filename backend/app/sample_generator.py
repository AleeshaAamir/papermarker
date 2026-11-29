"""Generates realistic scanned lined-paper answer sheet PNGs for seeded demo segments."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int) -> ImageFont.ImageFont:
    """Load a handwriting-like or clean fallback TrueType font available on Windows."""
    candidates = [
        "C:/Windows/Fonts/segoesc.ttf",   # Segoe Script (handwriting feel)
        "C:/Windows/Fonts/segoepr.ttf",   # Segoe Print
        "C:/Windows/Fonts/comic.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines():
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if bbox[2] - bbox[0] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def render_answer_sheet_image(
    output_path: Path,
    paper_uuid: str,
    subject: str,
    question_number: int,
    answer_text: str,
    smudged: bool = False,
    overwrite: bool = False,
) -> None:
    """Render a realistic lined-paper scanned answer segment image."""
    if output_path.exists() and not overwrite:
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)
    width = 1000
    line_spacing = 42
    top_margin = 95

    header_font = _load_font(18)
    body_font = _load_font(22)

    # Measure wrapped lines first so multi-paragraph DOC/PDF content isn't clipped
    probe_img = Image.new("RGB", (width, 620), (244, 241, 234))
    probe_draw = ImageDraw.Draw(probe_img)
    wrapped = _wrap_lines(probe_draw, answer_text, body_font, width - 165)
    height = max(620, min(1600, top_margin + len(wrapped) * line_spacing + 60))

    # Slightly off-white paper tone like a real scan
    paper_color = (244, 241, 234)
    img = Image.new("RGB", (width, height), paper_color)
    draw = ImageDraw.Draw(img)

    # Ruled horizontal lines and red left margin
    for y in range(top_margin, height - 30, line_spacing):
        draw.line([(40, y), (width - 40, y)], fill=(195, 210, 228), width=1)
    draw.line([(95, 25), (95, height - 25)], fill=(215, 130, 130), width=2)

    # Anonymized header stamped at top of segment
    draw.text(
        (110, 32),
        f"UUID: {paper_uuid}   |   {subject}   |   Q{question_number} Segment",
        fill=(60, 72, 88),
        font=header_font,
    )

    ink_color = (28, 44, 96)  # Blue ballpoint ink

    y_pos = top_margin - 28
    for idx, line in enumerate(wrapped):
        if y_pos > height - 50:
            break
        # Slight horizontal jitter to mimic natural handwriting flow
        x_jitter = 112 + ((idx * 7) % 9)
        draw.text((x_jitter, y_pos), line, fill=ink_color, font=body_font)
        y_pos += line_spacing

    if smudged:
        # Add realistic scan smudge / low-legibility artifacts for manual-review demo case
        overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ov_draw = ImageDraw.Draw(overlay)
        ov_draw.ellipse((140, 120, 860, 420), fill=(90, 90, 90, 125))
        ov_draw.rectangle((120, 180, 880, 340), fill=(55, 55, 55, 110))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    img.save(output_path, format="PNG")
