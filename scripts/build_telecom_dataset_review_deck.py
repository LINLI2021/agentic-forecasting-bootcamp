"""Build the telecom antenna-tilt dataset review meeting deck."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "implementations" / "telecom_kpi_forecasting" / "docs"
PPTX_PATH = OUT_DIR / "telecom-tilt-dataset-review-meeting.pptx"
NOTES_PATH = OUT_DIR / "telecom-tilt-dataset-review-meeting-speaker-notes.md"

W = 13.333
H = 7.5

NAVY = RGBColor(24, 33, 47)
INK = RGBColor(32, 42, 57)
MUTED = RGBColor(95, 105, 120)
LINE = RGBColor(215, 222, 231)
LIGHT = RGBColor(245, 247, 249)
WHITE = RGBColor(255, 255, 255)
PURPLE = RGBColor(75, 46, 131)
PURPLE_LIGHT = RGBColor(241, 237, 249)
GREEN = RGBColor(46, 135, 90)
GREEN_LIGHT = RGBColor(235, 247, 240)
TEAL = RGBColor(20, 126, 140)
TEAL_LIGHT = RGBColor(232, 247, 248)
AMBER = RGBColor(181, 108, 0)
AMBER_LIGHT = RGBColor(255, 247, 229)
RED = RGBColor(180, 35, 24)
RED_LIGHT = RGBColor(255, 239, 238)


def set_background(slide, color: RGBColor = WHITE) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_text(
    slide,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: int = 18,
    color: RGBColor = INK,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    font: str = "Aptos",
) -> object:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    frame.vertical_anchor = valign
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.alignment = align
    run = paragraph.runs[0]
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def add_bullets(
    slide,
    items: list[str],
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: int = 17,
    color: RGBColor = INK,
    spacing: int = 8,
) -> object:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.05)
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = f"• {item}"
        paragraph.level = 0
        paragraph.font.name = "Aptos"
        paragraph.font.size = Pt(size)
        paragraph.font.color.rgb = color
        paragraph.space_after = Pt(spacing)
        paragraph.line_spacing = 1.05
    return box


def add_panel(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor = LIGHT,
    line: RGBColor = LINE,
    radius: bool = True,
) -> object:
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line
    shape.line.width = Pt(1)
    return shape


def add_title(slide, title: str, subtitle: str | None = None, section: str | None = None) -> None:
    if section:
        add_text(slide, section.upper(), 0.58, 0.3, 2.4, 0.28, size=10, color=PURPLE, bold=True)
    add_text(slide, title, 0.58, 0.62, 12.1, 0.62, size=29, color=NAVY, bold=True)
    if subtitle:
        add_text(slide, subtitle, 0.58, 1.24, 12.0, 0.42, size=14, color=MUTED)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.58), Inches(1.69), Inches(12.15), Inches(0.02))
    line.fill.solid()
    line.fill.fore_color.rgb = LINE
    line.line.fill.background()


def add_footer(slide, number: int, label: str = "Initial dataset review | Antenna tilt KPI forecasting") -> None:
    add_text(slide, label, 0.58, 7.15, 8.8, 0.2, size=9, color=MUTED)
    add_text(slide, str(number), 12.25, 7.13, 0.45, 0.2, size=9, color=MUTED, align=PP_ALIGN.RIGHT)


def add_label(slide, text: str, x: float, y: float, w: float, color: RGBColor, bg: RGBColor) -> None:
    add_panel(slide, x, y, w, 0.36, fill=bg, line=bg)
    add_text(slide, text, x + 0.08, y + 0.07, w - 0.16, 0.18, size=10, color=color, bold=True, align=PP_ALIGN.CENTER)


def add_table(
    slide,
    rows: list[list[str]],
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    col_widths: list[float] | None = None,
    font_size: int = 13,
    header_fill: RGBColor = NAVY,
) -> object:
    table_shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    table = table_shape.table
    if col_widths:
        for index, width in enumerate(col_widths):
            table.columns[index].width = Inches(width)
    for row_idx, values in enumerate(rows):
        for col_idx, value in enumerate(values):
            cell = table.cell(row_idx, col_idx)
            cell.text = value
            cell.margin_left = Inches(0.1)
            cell.margin_right = Inches(0.1)
            cell.margin_top = Inches(0.05)
            cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if row_idx == 0 else (WHITE if row_idx % 2 else LIGHT)
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.name = "Aptos"
                paragraph.font.size = Pt(font_size if row_idx else font_size - 1)
                paragraph.font.bold = row_idx == 0
                paragraph.font.color.rgb = WHITE if row_idx == 0 else INK
    return table_shape


def add_notes(slide, notes: str) -> None:
    with suppress(AttributeError):
        slide.notes_slide.notes_text_frame.text = notes


def make_deck() -> tuple[Presentation, list[tuple[str, str]]]:  # noqa: PLR0915
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    blank = prs.slide_layouts[6]
    notes: list[tuple[str, str]] = []

    # 1. Title
    slide = prs.slides.add_slide(blank)
    set_background(slide, NAVY)
    slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.16), Inches(H)).fill.solid()
    slide.shapes[-1].fill.fore_color.rgb = GREEN
    slide.shapes[-1].line.fill.background()
    add_text(slide, "INITIAL DATASET REVIEW", 0.72, 0.7, 3.4, 0.3, size=12, color=RGBColor(184, 208, 194), bold=True)
    add_text(slide, "Antenna Tilt KPI Forecasting", 0.72, 1.38, 11.6, 0.82, size=34, color=WHITE, bold=True)
    add_text(
        slide,
        "Dataset requirements, preparation decisions and POC readiness",
        0.72,
        2.3,
        10.8,
        0.48,
        size=19,
        color=RGBColor(213, 220, 231),
    )
    add_text(
        slide,
        "Samsung LTE/NR | Tilt-only | 7 daily leads",
        0.72,
        3.08,
        7.2,
        0.35,
        size=15,
        color=RGBColor(162, 219, 189),
        bold=True,
    )
    timeline_y = 4.45
    stages = [("History", PURPLE), ("Forecast", TEAL), ("Tilt activation", AMBER), ("7-day ground truth", GREEN)]
    for index, (label, color) in enumerate(stages):
        x = 0.82 + index * 2.85
        circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(timeline_y), Inches(0.34), Inches(0.34))
        circle.fill.solid()
        circle.fill.fore_color.rgb = color
        circle.line.fill.background()
        add_text(slide, label, x - 0.12, timeline_y + 0.52, 1.8, 0.3, size=13, color=WHITE, bold=True)
        if index < len(stages) - 1:
            line = slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT,
                Inches(x + 0.34),
                Inches(timeline_y + 0.17),
                Inches(x + 2.83),
                Inches(timeline_y + 0.17),
            )
            line.line.color.rgb = RGBColor(113, 126, 143)
            line.line.width = Pt(2)
    add_text(slide, "Meeting date: 2 July 2026", 0.72, 6.55, 4.0, 0.3, size=13, color=RGBColor(170, 181, 195))
    add_notes(
        slide,
        "Open by stating that this is a data-readiness meeting, not a final model-selection meeting. The desired outcome is agreement on the first extract, the first KPI, the first sites and the owners for each data gap.",
    )
    notes.append(("1. Antenna Tilt KPI Forecasting", slide.notes_slide.notes_text_frame.text))

    # 2. Outcomes
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "What we need to decide today",
        "A useful meeting ends with an agreed first dataset, not just a list of interesting fields.",
        "Meeting outcome",
    )
    cards = [
        ("01", "Forecast grain", "Are we forecasting by cell, sector or carrier?", PURPLE, PURPLE_LIGHT),
        ("02", "First KPI", "Which KPI has the clearest definition and cleanest history?", TEAL, TEAL_LIGHT),
        ("03", "Initial sites", "Which 5-10 sites best represent the POC conditions?", GREEN, GREEN_LIGHT),
        ("04", "Data gaps", "Who will resolve timestamps, mappings, missingness and access?", AMBER, AMBER_LIGHT),
    ]
    for i, (num, heading, body, color, bg) in enumerate(cards):
        x = 0.63 + (i % 2) * 6.18
        y = 2.02 + (i // 2) * 2.18
        add_panel(slide, x, y, 5.86, 1.78, fill=bg, line=color)
        add_text(slide, num, x + 0.25, y + 0.22, 0.55, 0.32, size=16, color=color, bold=True)
        add_text(slide, heading, x + 0.93, y + 0.2, 4.5, 0.34, size=20, color=NAVY, bold=True)
        add_text(slide, body, x + 0.93, y + 0.72, 4.45, 0.64, size=15, color=INK)
    add_panel(slide, 0.63, 6.48, 12.04, 0.44, fill=LIGHT, line=LIGHT)
    add_text(
        slide,
        "Not required today: final algorithm, production architecture or causal proof of tilt impact.",
        0.86,
        6.58,
        11.6,
        0.2,
        size=13,
        color=MUTED,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_footer(slide, 2)
    add_notes(
        slide,
        "Ask the room to confirm these four decisions at the beginning. This keeps discussion focused. If a topic does not help make one of these decisions, park it for a later design session.",
    )
    notes.append(("2. What we need to decide today", slide.notes_slide.notes_text_frame.text))

    # 3. Forecast contract
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "The forecast contract defines the dataset",
        "Every row and timestamp should support this one repeatable question.",
        "Use case",
    )
    add_panel(slide, 0.62, 1.98, 12.05, 1.0, fill=PURPLE_LIGHT, line=PURPLE)
    add_text(
        slide,
        "Before a planned antenna tilt change, forecast the affected cell's daily KPI values for days 1-7 after actual activation.",
        0.94,
        2.25,
        11.4,
        0.42,
        size=20,
        color=NAVY,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    timeline_y = 3.68
    labels = [
        ("KPI history", "8-12+ weeks", PURPLE),
        ("Prediction issued", "information cutoff", TEAL),
        ("Tilt activated", "actual activation", AMBER),
        ("Observed KPI", "lead days 1-7", GREEN),
    ]
    for i, (heading, sub, color) in enumerate(labels):
        x = 0.72 + i * 3.06
        add_panel(slide, x, timeline_y, 2.45, 1.18, fill=WHITE, line=color)
        add_text(
            slide,
            heading,
            x + 0.16,
            timeline_y + 0.18,
            2.13,
            0.28,
            size=16,
            color=color,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        add_text(slide, sub, x + 0.16, timeline_y + 0.62, 2.13, 0.24, size=13, color=MUTED, align=PP_ALIGN.CENTER)
        if i < 3:
            arrow = slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT,
                Inches(x + 2.48),
                Inches(timeline_y + 0.59),
                Inches(x + 2.98),
                Inches(timeline_y + 0.59),
            )
            arrow.line.color.rgb = MUTED
            arrow.line.width = Pt(1.5)
            arrow.line.end_arrowhead = True
    add_label(slide, "TILT-ONLY", 0.74, 5.38, 1.48, PURPLE, PURPLE_LIGHT)
    add_text(
        slide,
        "First scope: one primary KPI, site-specific forecasts, Samsung LTE/NR reported separately when needed.",
        2.4,
        5.4,
        9.9,
        0.35,
        size=15,
        color=INK,
    )
    add_panel(slide, 0.74, 6.02, 11.9, 0.62, fill=AMBER_LIGHT, line=AMBER)
    add_text(
        slide,
        "Three timestamps must remain separate: prediction_issued_at | planned_activation | actual_activation",
        0.95,
        6.19,
        11.45,
        0.23,
        size=14,
        color=AMBER,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_footer(slide, 3)
    add_notes(
        slide,
        "Use this slide to align the group on the exact prediction task. Stress that actual activation is needed to align ground truth, while prediction issued time is the information cutoff.",
    )
    notes.append(("3. The forecast contract defines the dataset", slide.notes_slide.notes_text_frame.text))

    # 4. Two questions
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Two questions require different evidence",
        "The initial POC should answer Question A first.",
        "Scope boundary",
    )
    add_panel(slide, 0.65, 2.0, 5.82, 4.45, fill=GREEN_LIGHT, line=GREEN)
    add_label(slide, "QUESTION A | INITIAL POC", 0.94, 2.28, 2.5, GREEN, WHITE)
    add_text(
        slide, "Can we forecast a known cell's future KPI?", 0.94, 2.92, 5.05, 0.68, size=23, color=NAVY, bold=True
    )
    add_text(slide, "Evidence needed", 0.94, 3.8, 2.2, 0.25, size=13, color=GREEN, bold=True)
    add_bullets(
        slide,
        ["That cell's own KPI history", "Reliable timestamps and entity IDs", "A later untouched evaluation window"],
        0.94,
        4.2,
        4.95,
        1.35,
        size=16,
    )
    add_text(slide, "Feasible with 5-20 sites", 0.94, 5.83, 4.9, 0.28, size=17, color=GREEN, bold=True)

    add_panel(slide, 6.86, 2.0, 5.82, 4.45, fill=AMBER_LIGHT, line=AMBER)
    add_label(slide, "QUESTION B | LATER EVIDENCE", 7.15, 2.28, 2.7, AMBER, WHITE)
    add_text(
        slide, "Can we estimate the impact caused by tilt?", 7.15, 2.92, 5.05, 0.68, size=23, color=NAVY, bold=True
    )
    add_text(slide, "Additional evidence needed", 7.15, 3.8, 2.7, 0.25, size=13, color=AMBER, bold=True)
    add_bullets(
        slide,
        [
            "Comparable historical tilt events",
            "Change configuration before and after",
            "Controls for outages, load and other changes",
        ],
        7.15,
        4.2,
        4.95,
        1.35,
        size=16,
    )
    add_text(slide, "Prefer 30-50+ events for exploration", 7.15, 5.83, 5.0, 0.28, size=17, color=AMBER, bold=True)
    add_footer(slide, 4)
    add_notes(
        slide,
        "This distinction prevents the meeting from rejecting a useful site-specific forecasting POC merely because causal tilt evidence is not yet sufficient. Question B is valuable, but it has a higher data requirement.",
    )
    notes.append(("4. Two questions require different evidence", slide.notes_slide.notes_text_frame.text))

    # 5. Data model
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Minimum viable dataset: four connected domains",
        "The join keys and timestamps matter as much as the field list.",
        "Dataset design",
    )
    domains = [
        ("1", "Change event", "change_id\nsite/cell mapping\nplanned + actual activation", PURPLE, PURPLE_LIGHT),
        ("2", "Tilt configuration", "old/new mechanical tilt\nold/new electrical tilt\ntilt_delta", TEAL, TEAL_LIGHT),
        ("3", "Hourly KPI", "timestamp + cell_id\nKPI value\nnumerator/denominator + quality", GREEN, GREEN_LIGHT),
        ("4", "Context", "traffic + alarms\nchange ticket\navailable_at_cutoff", AMBER, AMBER_LIGHT),
    ]
    for i, (num, title, body, color, bg) in enumerate(domains):
        x = 0.66 + i * 3.07
        add_panel(slide, x, 2.05, 2.72, 3.18, fill=bg, line=color)
        circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.16), Inches(2.25), Inches(0.44), Inches(0.44))
        circle.fill.solid()
        circle.fill.fore_color.rgb = color
        circle.line.fill.background()
        add_text(slide, num, x + 0.16, 2.33, 0.44, 0.2, size=12, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, title, x + 0.72, 2.25, 1.75, 0.36, size=18, color=NAVY, bold=True)
        add_text(
            slide, body, x + 0.2, 3.0, 2.32, 1.52, size=14, color=INK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE
        )
        if i < 3:
            arrow = slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT, Inches(x + 2.74), Inches(3.65), Inches(x + 3.03), Inches(3.65)
            )
            arrow.line.color.rgb = MUTED
            arrow.line.width = Pt(1.5)
            arrow.line.end_arrowhead = True
    add_panel(slide, 0.66, 5.67, 11.94, 0.82, fill=LIGHT, line=LINE)
    add_text(slide, "Required join path", 0.9, 5.88, 1.62, 0.25, size=13, color=PURPLE, bold=True)
    add_text(
        slide,
        "change_id → affected cell/sector → daily aggregated KPI series → post-activation ground truth",
        2.42,
        5.83,
        9.68,
        0.35,
        size=17,
        color=NAVY,
        bold=True,
    )
    add_footer(slide, 5)
    add_notes(
        slide,
        "Walk through the join path. Ask the data owners to show one real example from a change record through to the corresponding KPI rows. A successful one-record trace is more useful than a broad field inventory with uncertain joins.",
    )
    notes.append(("5. Minimum viable dataset", slide.notes_slide.notes_text_frame.text))

    # 6. Inventory snapshot
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Dataset inventory: complete these values in the meeting",
        "Use actual counts and date ranges; avoid 'available' without evidence.",
        "Inventory",
    )
    rows = [
        ["Dataset measure", "Current value", "Decision / owner"],
        ["Sites and affected cells", "[Enter count]", "Select 5-10 representative sites"],
        ["Hourly KPI date range", "[Start] to [End]", "Confirm 8-12+ weeks per series"],
        ["Available KPI names", "[Enter list]", "Choose one primary KPI"],
        ["Missing / duplicate hours", "[Enter % / count]", "Set cleaning rule and owner"],
        ["Historical tilt events", "[Enter count]", "Separate usable vs incomplete events"],
        ["Actual activation coverage", "[Enter %]", "Confirm timestamp source of truth"],
        ["Pre-cutoff engineering text", "[Yes / No / Partial]", "Confirm timestamps and versions"],
        ["Data-use approval", "[Confirmed / Pending]", "Name approver and due date"],
    ]
    add_table(slide, rows, 0.66, 1.96, 12.0, 4.92, col_widths=[3.15, 2.55, 6.3], font_size=13)
    add_footer(slide, 6)
    add_notes(
        slide,
        "This is the working slide for the discussion. Replace placeholders live if possible. If a value is unknown, record the owner and due date rather than estimating it in the room.",
    )
    notes.append(("6. Dataset inventory", slide.notes_slide.notes_text_frame.text))

    # 7. Quality checks
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Quality review: four gates before model development",
        "A large dataset with uncertain alignment is less useful than a small clean extract.",
        "Quality",
    )
    checks = [
        ("A", "Identity", ["Stable site/cell IDs", "Declared grain", "LTE/NR and band mapped"], PURPLE, PURPLE_LIGHT),
        (
            "B",
            "Time",
            ["Timezone known", "Actual activation reliable", "No duplicate or missing hours"],
            TEAL,
            TEAL_LIGHT,
        ),
        (
            "C",
            "KPI",
            ["Definition and units", "Numerator/denominator", "Counter reset and quality flags"],
            GREEN,
            GREEN_LIGHT,
        ),
        (
            "D",
            "Context",
            ["Other changes / outages", "Text version timestamps", "Only pre-cutoff information"],
            AMBER,
            AMBER_LIGHT,
        ),
    ]
    for i, (letter, heading, bullets, color, bg) in enumerate(checks):
        x = 0.65 + (i % 2) * 6.18
        y = 2.0 + (i // 2) * 2.2
        add_panel(slide, x, y, 5.85, 1.83, fill=bg, line=color)
        add_text(slide, letter, x + 0.22, y + 0.18, 0.5, 0.42, size=22, color=color, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, heading, x + 0.86, y + 0.18, 2.2, 0.34, size=19, color=NAVY, bold=True)
        add_bullets(slide, bullets, x + 0.88, y + 0.66, 4.55, 0.93, size=14, spacing=4)
    add_panel(slide, 0.65, 6.46, 12.03, 0.42, fill=RED_LIGHT, line=RED)
    add_text(
        slide,
        "Stop condition: if change_id cannot be mapped to the affected KPI entity or actual activation is unreliable, do not begin impact modelling.",
        0.92,
        6.56,
        11.5,
        0.22,
        size=13,
        color=RED,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_footer(slide, 7)
    add_notes(
        slide,
        "Use the four gates as the dataset acceptance checklist. Identity and time are the most important. A model cannot repair an incorrect cell mapping or an unknown activation timestamp.",
    )
    notes.append(("7. Quality review", slide.notes_slide.notes_text_frame.text))

    # 8. POC scale
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Recommended first extract and evaluation split",
        "Start small enough to inspect manually, but broad enough to test repeatability.",
        "POC plan",
    )
    phases = [
        ("DEVELOP", "5-10 sites", "Build joins and validate the pipeline", PURPLE, PURPLE_LIGHT),
        ("POC", "5-20 sites", "At least 8-12 weeks hourly history", TEAL, TEAL_LIGHT),
        ("EVALUATE", "Last 2-4 weeks", "Keep untouched until design is frozen", GREEN, GREEN_LIGHT),
        ("TILT IMPACT", "30-50+ events", "Needed only for exploratory impact claims", AMBER, AMBER_LIGHT),
    ]
    for i, (phase, count, purpose, color, bg) in enumerate(phases):
        x = 0.64 + i * 3.08
        add_panel(slide, x, 2.08, 2.72, 2.78, fill=bg, line=color)
        add_text(slide, phase, x + 0.18, 2.3, 2.36, 0.25, size=11, color=color, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, count, x + 0.18, 2.88, 2.36, 0.42, size=23, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, purpose, x + 0.25, 3.62, 2.22, 0.72, size=14, color=INK, align=PP_ALIGN.CENTER)
    add_panel(slide, 0.65, 5.32, 12.02, 1.04, fill=LIGHT, line=LINE)
    add_text(slide, "Evaluation rule", 0.92, 5.56, 1.45, 0.25, size=13, color=GREEN, bold=True)
    add_text(
        slide,
        "Split chronologically. Never place hours from the same tilt event in both development and evaluation.",
        2.26,
        5.5,
        9.85,
        0.42,
        size=17,
        color=NAVY,
        bold=True,
    )
    add_text(
        slide,
        "A completely unseen-site test is required only if deployment to new sites is an explicit objective.",
        2.26,
        6.02,
        9.85,
        0.3,
        size=14,
        color=MUTED,
    )
    add_footer(slide, 8)
    add_notes(
        slide,
        "Explain that site count and event count answer different questions. Five to twenty sites can support a site-specific forecasting POC. Historical tilt events are needed for stronger claims about tilt response.",
    )
    notes.append(("8. Recommended first extract", slide.notes_slide.notes_text_frame.text))

    # 9. Method ladder
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Method ladder: data requirements increase by stage",
        "Model selection follows data readiness; it should not drive the first extract.",
        "Methods",
    )
    method_rows = [
        ["Method", "What it uses", "Role in first POC"],
        ["Seasonal Naive", "Same hour yesterday / last week", "Required minimum baseline"],
        ["AutoARIMA or ETS", "Each cell's own KPI history", "Required statistical baseline"],
        ["LLM / Agent structured-only", "KPI summary + baseline forecast", "Required comparison"],
        ["LLM / Agent + text", "Above + pre-cutoff engineering context", "Required text-value test"],
        ["Change-aware LightGBM", "Many sites + structured tilt events", "Optional later phase"],
    ]
    add_table(slide, method_rows, 0.67, 2.0, 12.0, 3.8, col_widths=[3.05, 4.65, 4.3], font_size=14)
    add_panel(slide, 0.67, 6.08, 12.0, 0.62, fill=PURPLE_LIGHT, line=PURPLE)
    add_text(
        slide,
        "Core comparison: Agent structured-only vs Agent + pre-cutoff text. This isolates whether engineering text adds value.",
        0.92,
        6.26,
        11.5,
        0.26,
        size=14,
        color=PURPLE,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_footer(slide, 9)
    add_notes(
        slide,
        "Keep this discussion brief. The dataset meeting only needs to confirm that the data can support the method ladder. LightGBM is optional because a global model requires substantially more cross-site events.",
    )
    notes.append(("9. Method ladder", slide.notes_slide.notes_text_frame.text))

    # 10. Risks
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Known risks and the preparation rule for each",
        "Record each risk as a field, filter or reporting limitation.",
        "Controls",
    )
    risk_rows = [
        ["Risk", "Preparation rule", "If unresolved"],
        ["Post-change information leakage", "Filter all inputs by prediction_issued_at", "Backtest is invalid"],
        [
            "Planned time differs from actual",
            "Store both timestamps; align ground truth to actual",
            "Lead hours are wrong",
        ],
        ["Other outages or changes", "Add overlap / alarm flags", "Do not attribute outcome to tilt"],
        ["Inconsistent KPI definitions", "Preserve units, numerator and denominator", "Do not combine series"],
        ["Synthetic-only dataset", "Label result as technical pipeline POC", "No business-effectiveness claim"],
        ["Too few tilt events", "Forecast KPI path; treat tilt impact as exploratory", "No calibrated impact claim"],
    ]
    add_table(slide, risk_rows, 0.64, 1.96, 12.05, 4.72, col_widths=[3.05, 5.1, 3.9], font_size=13, header_fill=RED)
    add_footer(slide, 10)
    add_notes(
        slide,
        "This slide establishes the interpretation boundaries. The most important message is that forecasting observed KPI is valid, while causal claims about tilt require additional controls and evidence.",
    )
    notes.append(("10. Known risks", slide.notes_slide.notes_text_frame.text))

    # 11. Actions
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide, "Close with decisions, owners and dates", "Complete this table before the meeting ends.", "Next steps"
    )
    action_rows = [
        ["Decision / action", "Owner", "Due", "Status"],
        ["Confirm forecast grain and entity keys", "[Name]", "[Date]", "Open"],
        ["Select first KPI and approve definition", "[Name]", "[Date]", "Open"],
        ["Select 5-10 development sites", "[Name]", "[Date]", "Open"],
        ["Profile missing, duplicate and abnormal hours", "[Name]", "[Date]", "Open"],
        ["Validate change-to-cell mapping and activation time", "[Name]", "[Date]", "Open"],
        ["Confirm pre-cutoff text and data-use approval", "[Name]", "[Date]", "Open"],
        ["Deliver first POC-ready extract", "[Name]", "[Date]", "Open"],
    ]
    add_table(
        slide, action_rows, 0.65, 1.95, 12.02, 4.4, col_widths=[6.15, 2.1, 1.65, 2.12], font_size=13, header_fill=GREEN
    )
    add_panel(slide, 0.65, 6.58, 12.02, 0.36, fill=GREEN_LIGHT, line=GREEN)
    add_text(
        slide,
        "Meeting success = an agreed extract specification with named owners and dates.",
        0.9,
        6.65,
        11.5,
        0.2,
        size=14,
        color=GREEN,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_footer(slide, 11)
    add_notes(
        slide,
        "Do not end with only a verbal agreement. Fill in owners and dates. Confirm where the extract specification and issue log will be stored.",
    )
    notes.append(("11. Close with decisions, owners and dates", slide.notes_slide.notes_text_frame.text))

    # 12. Appendix field checklist
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide, "Appendix: minimum field checklist", "Use this as the starting schema for the first extract.", "Appendix"
    )
    field_rows = [
        ["Domain", "Minimum fields"],
        ["Change event", "change_id, status, planned_activation, actual_activation, prediction cutoff"],
        ["Entity", "site_id, sector_id, cell_id, technology, band, carrier"],
        ["Tilt config", "old/new mechanical tilt, old/new electrical tilt, total tilt, tilt_delta"],
        ["Hourly KPI", "timestamp, cell_id, kpi_name, value, numerator, denominator, quality flag"],
        ["Traffic / alarms", "active users, volume, PRB utilization, alarm start/clear, overlap flags"],
        ["Text", "document_id, change_id, created_at, available_at_cutoff, type, text"],
    ]
    add_table(slide, field_rows, 0.65, 2.0, 12.02, 4.65, col_widths=[2.55, 9.47], font_size=14, header_fill=PURPLE)
    add_footer(slide, 12, "Appendix | Minimum field checklist")
    add_notes(
        slide,
        "Use this slide only if the discussion reaches field-level detail. It is a minimum schema, not a request to include every possible telecom counter in the first extract.",
    )
    notes.append(("12. Appendix: minimum field checklist", slide.notes_slide.notes_text_frame.text))

    # 13. Appendix glossary
    slide = prs.slides.add_slide(blank)
    set_background(slide)
    add_title(
        slide,
        "Appendix: terms used in the discussion",
        "Plain-language definitions for a mixed technical and business audience.",
        "Appendix",
    )
    glossary_rows = [
        ["Term", "Plain-language meaning"],
        ["Forecast origin", "The moment the prediction is issued and information is cut off"],
        ["Lead hour", "How many hours after activation a KPI value refers to"],
        ["Ground truth", "The actual observed KPI used to score the forecast"],
        ["Baseline", "A simple comparison method that a complex model must beat"],
        ["Rolling backtest", "Repeatedly simulate forecasting from earlier historical dates"],
        ["Data leakage", "The model sees information that was not available at forecast time"],
        ["Site-specific", "A forecast for a known site's own KPI series"],
        ["Global model", "One model trained across many sites to learn shared patterns"],
    ]
    add_table(slide, glossary_rows, 0.65, 1.96, 12.02, 4.96, col_widths=[3.0, 9.02], font_size=13, header_fill=TEAL)
    add_footer(slide, 13, "Appendix | Glossary")
    add_notes(
        slide,
        "Use this slide when terminology becomes a barrier. The key distinction for this meeting is site-specific forecasting versus a global cross-site model.",
    )
    notes.append(("13. Appendix: glossary", slide.notes_slide.notes_text_frame.text))

    return prs, notes


def write_notes(notes: list[tuple[str, str]]) -> None:
    lines = [
        "# Antenna Tilt KPI Forecasting: Dataset Review Speaker Notes",
        "",
        "These notes accompany `telecom-tilt-dataset-review-meeting.pptx`.",
        "Regenerate both files with `python scripts/build_telecom_dataset_review_deck.py`.",
        "",
    ]
    for title, note in notes:
        lines.extend([f"## {title}", "", note.strip(), ""])
    NOTES_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    presentation, speaker_notes = make_deck()
    presentation.save(PPTX_PATH)
    write_notes(speaker_notes)
    print(PPTX_PATH)
    print(NOTES_PATH)
