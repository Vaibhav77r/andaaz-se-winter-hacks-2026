"""PDF export service generating heirloom-styled printable recipe cards with ReportLab."""

from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.recipe_schema import RecipeResponse

STATUS_LABELS = {
    "explicitly_mentioned": "Explicitly mentioned",
    "ai_estimated": "AI-estimated",
    "not_specified": "Not specified",
    "needs_confirmation": "Needs confirmation",
}

TERRACOTTA = colors.HexColor("#A65D3F")
CREAM_BG = colors.HexColor("#FAF7F0")
BEIGE_SURFACE = colors.HexColor("#F2EAE0")
DEEP_BROWN = colors.HexColor("#29231F")
MUTED_BROWN = colors.HexColor("#81766D")
BORDER_SAND = colors.HexColor("#D9B99B")


def generate_recipe_pdf(recipe: RecipeResponse) -> bytes:
    """Render a complete, structured recipe PDF document and return its bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"{recipe.title} — Andaaz Se",
    )

    styles = getSampleStyleSheet()
    brand_style = ParagraphStyle(
        "Brand",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=TERRACOTTA,
        spaceAfter=4,
    )
    title_style = ParagraphStyle(
        "RecipeTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=22,
        leading=26,
        textColor=DEEP_BROWN,
        alignment=0,
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=MUTED_BROWN,
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=TERRACOTTA,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=DEEP_BROWN,
        spaceAfter=5,
    )
    muted_small = ParagraphStyle(
        "MutedSmall",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8.5,
        leading=12,
        textColor=MUTED_BROWN,
        spaceAfter=4,
    )

    story = []
    mode_tag = "DEMO SAMPLE" if recipe.is_demo or recipe.source_mode == "demo" else "LIVE AWS PRESERVATION"
    story.append(Paragraph(f"ANDAAZ SE · PRESERVING GENERATIONS · {escape(mode_tag)}", brand_style))
    story.append(Paragraph(escape(recipe.title), title_style))

    meta_parts = [
        f"Cook: {recipe.cook_name or 'Family Kitchen'}",
        f"Language: {recipe.language}",
        f"Cuisine: {recipe.cuisine or 'Traditional'}",
    ]
    if recipe.prep_time:
        meta_parts.append(f"Prep: {recipe.prep_time}")
    if recipe.cook_time:
        meta_parts.append(f"Cook: {recipe.cook_time}")
    if recipe.servings:
        meta_parts.append(f"Servings: {recipe.servings}")
    story.append(Paragraph(escape("  |  ".join(meta_parts)), subtitle_style))

    if recipe.description:
        story.append(Paragraph(escape(recipe.description), body_style))

    if recipe.warnings:
        story.append(Paragraph("Transparency & Processing Notes", heading_style))
        for warn in recipe.warnings:
            story.append(Paragraph(f"• {escape(warn)}", muted_small))

    # Ingredients Table
    story.append(Paragraph("Ingredients", heading_style))
    if recipe.ingredients:
        rows = [[
            Paragraph("<b>Ingredient</b>", body_style),
            Paragraph("<b>Quantity</b>", body_style),
            Paragraph("<b>Confidence / Status</b>", body_style),
        ]]
        for ing in recipe.ingredients:
            qty_parts = [p for p in [ing.quantity, ing.unit] if p]
            qty_text = " ".join(qty_parts) if qty_parts else "Not specified"
            note = f"<br/><font size='8' color='#81766D'>{escape(ing.preparation_note)}</font>" if ing.preparation_note else ""
            status_text = STATUS_LABELS.get(ing.status, ing.status)
            rows.append([
                Paragraph(f"{escape(ing.name)}{note}", body_style),
                Paragraph(escape(qty_text), body_style),
                Paragraph(f"{escape(status_text)} ({escape(ing.confidence)})", muted_small),
            ])
        table = Table(rows, colWidths=[2.8 * inch, 1.8 * inch, 2.2 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), BEIGE_SURFACE),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_SAND),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_SAND),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(table)
    else:
        story.append(Paragraph("No ingredients extracted yet.", body_style))

    # Cooking Steps
    story.append(Paragraph("Synchronized Audio + Visual Instructions", heading_style))
    for step in recipe.steps:
        stage_prefix = f"[{escape(step.stage)}] " if step.stage else ""
        ts_suffix = f" (Timestamp: {escape(step.timestamp)})" if step.timestamp else ""
        story.append(
            Paragraph(
                f"<b>{step.step_number}. {stage_prefix}</b>{escape(step.instruction)}{ts_suffix}",
                body_style,
            )
        )
        if step.spoken_instruction:
            story.append(Paragraph(f"<i>Spoken:</i> &ldquo;{escape(step.spoken_instruction)}&rdquo;", muted_small))
        if step.detected_action:
            gesture_tag = f" [{escape(step.gesture_type.replace('_', ' '))}]" if step.gesture_type else ""
            story.append(Paragraph(f"<i>Action{gesture_tag}:</i> {escape(step.detected_action)}", muted_small))
        if step.visual_cue:
            story.append(Paragraph(f"<i>Cooking cue:</i> {escape(step.visual_cue)}", muted_small))
        if step.approximate_quantity:
            story.append(Paragraph(f"<i>Supported approx. quantity:</i> {escape(step.approximate_quantity)}", muted_small))
        if step.uncertainty_explanation:
            story.append(Paragraph(f"<i>Uncertainty note:</i> {escape(step.uncertainty_explanation)}", muted_small))

    # Family Tips
    if recipe.family_tips:
        story.append(Paragraph("Family Tips & Culinary Wisdom", heading_style))
        for tip in recipe.family_tips:
            story.append(Paragraph(f"• {escape(tip)}", body_style))

    # Uncertainties
    if recipe.uncertainties:
        story.append(Paragraph("Items Needing Confirmation", heading_style))
        for item in recipe.uncertainties:
            story.append(Paragraph(f"• {escape(item)}", muted_small))

    # Original Transcript & Translation
    if recipe.transcript:
        story.append(Paragraph(f"Original Transcript ({escape(recipe.language)})", heading_style))
        story.append(Paragraph(escape(recipe.transcript), body_style))

    if recipe.translation:
        story.append(Paragraph("English Translation", heading_style))
        story.append(Paragraph(escape(recipe.translation), body_style))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "Preserved with Andaaz Se — Traditional Recipe Preservation Platform",
            muted_small,
        )
    )

    doc.build(story)
    return buffer.getvalue()
