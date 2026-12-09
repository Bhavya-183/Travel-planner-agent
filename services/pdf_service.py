"""Professional ReportLab PDF travel dossier generator for TravelMind AI."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config import Config

# Brand Palette
NAVY = colors.HexColor("#0B132B")
NAVY_MID = colors.HexColor("#1C2541")
TURQUOISE = colors.HexColor("#0D9488")
TURQUOISE_LIGHT = colors.HexColor("#E6F7F5")
IVORY = colors.HexColor("#FAF8F5")
CORAL = colors.HexColor("#E76F51")
CORAL_LIGHT = colors.HexColor("#FDF0EC")
SLATE = colors.HexColor("#475569")
BORDER_COLOR = colors.HexColor("#CBD5E1")


def _safe(text: Any) -> str:
    """Escape XML special characters before passing dynamic text to ReportLab Paragraphs."""
    return escape(str(text or "")).replace("\n", "<br/>")


def _draw_page_chrome(canvas, doc) -> None:
    """Render subtle top rule and page footer on every page."""
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(TURQUOISE)
    canvas.setLineWidth(1.5)
    canvas.line(18 * mm, height - 13 * mm, width - 18 * mm, height - 13 * mm)

    canvas.setFont("Helvetica", 8.5)
    canvas.setFillColor(SLATE)
    canvas.drawString(18 * mm, 11 * mm, "TravelMind AI — Five Intelligent Agents. One Perfect Journey.")
    canvas.drawRightString(width - 18 * mm, 11 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_trip_pdf(plan_data: dict[str, Any], output_path: Path | None = None, trip_id: int | None = None) -> Path:
    """Generate a clean, branded ReportLab PDF travel report and return the file path."""
    Config.GENERATED_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        filename = f"TravelMind_Trip_{trip_id or 'Plan'}.pdf"
        output_path = Config.GENERATED_REPORTS_DIR / filename

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="TravelMind AI Travel Report",
        author="TravelMind AI",
    )

    base_styles = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle(
            "BrandTitle",
            parent=base_styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=colors.white,
            spaceAfter=2,
        ),
        "tagline": ParagraphStyle(
            "BrandTagline",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#99F6E4"),
        ),
        "h2": ParagraphStyle(
            "SectionH2",
            parent=base_styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=17,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "h3": ParagraphStyle(
            "SectionH3",
            parent=base_styles["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=NAVY_MID,
            spaceBefore=6,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "BodyTextTM",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=4,
        ),
        "muted": ParagraphStyle(
            "MutedTM",
            parent=base_styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.5,
            leading=12,
            textColor=SLATE,
            spaceAfter=4,
        ),
        "notice": ParagraphStyle(
            "NoticeTM",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.8,
            leading=12.5,
            textColor=colors.HexColor("#9A3412"),
        ),
        "table_hdr": ParagraphStyle(
            "TableHeader",
            parent=base_styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "TableCell",
            parent=base_styles["Normal"],
            fontName="Helvetica",
            fontSize=8.8,
            leading=12,
            textColor=colors.HexColor("#1E293B"),
        ),
    }

    story: list[Any] = []
    prefs = plan_data.get("preferences", {})
    selected_dest = plan_data.get("selected_destination", prefs.get("destination_preference", "Custom Journey"))
    mode = plan_data.get("mode", "live")
    sym = prefs.get("currency_symbol", f"{prefs.get('currency', 'USD')} ")

    # 1. Branded Header Banner
    banner_table = Table(
        [
            [Paragraph("TravelMind AI — Personal Travel Dossier", styles["brand"])],
            [Paragraph("Five Intelligent Agents. One Perfect Journey.", styles["tagline"])],
        ],
        colWidths=[174 * mm],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 12),
                ("BOTTOMPADDING", (0, 1), (0, 1), 12),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 8))

    # Demo mode notice when applicable
    if mode == "demo":
        demo_box = Table(
            [[Paragraph(_safe(plan_data.get("mode_notice", "DEMO MODE: Sample data shown.")), styles["notice"])]],
            colWidths=[174 * mm],
        )
        demo_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), CORAL_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, CORAL),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.append(demo_box)
        story.append(Spacer(1, 8))

    # 2. Trip Overview
    story.append(Paragraph("1. Trip Overview", styles["h2"]))
    overview_rows = [
        [
            Paragraph("<b>Primary Destination</b>", styles["table_cell"]),
            Paragraph(_safe(selected_dest), styles["table_cell"]),
            Paragraph("<b>Origin</b>", styles["table_cell"]),
            Paragraph(_safe(prefs.get("starting_location", "-")), styles["table_cell"]),
        ],
        [
            Paragraph("<b>Travel Window</b>", styles["table_cell"]),
            Paragraph(
                _safe(f"{prefs.get('departure_date', '')} to {prefs.get('return_date', '')} ({prefs.get('trip_days', '?')} days)"),
                styles["table_cell"],
            ),
            Paragraph("<b>Travelers</b>", styles["table_cell"]),
            Paragraph(_safe(f"{prefs.get('travelers', 1)} traveler(s)"), styles["table_cell"]),
        ],
        [
            Paragraph("<b>Target Budget</b>", styles["table_cell"]),
            Paragraph(_safe(f"{sym}{float(prefs.get('budget', 0)):,.2f} ({prefs.get('currency', 'USD')})"), styles["table_cell"]),
            Paragraph("<b>Interests</b>", styles["table_cell"]),
            Paragraph(_safe(", ".join(prefs.get("interests", []))), styles["table_cell"]),
        ],
    ]
    overview_table = Table(overview_rows, colWidths=[34 * mm, 53 * mm, 28 * mm, 59 * mm])
    overview_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), IVORY),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(overview_table)
    story.append(Spacer(1, 6))
    story.append(Paragraph(_safe(plan_data.get("executive_summary", "")), styles["body"]))

    conflicts = plan_data.get("conflicts_detected") or []
    if conflicts:
        story.append(Paragraph("Coordinator Consistency Checks", styles["h3"]))
        for item in conflicts:
            story.append(
                Paragraph(
                    f"• <b>[{_safe(item.get('severity', 'info').upper())}] {_safe(item.get('area'))}:</b> "
                    f"{_safe(item.get('message'))} <i>Resolution: {_safe(item.get('resolution'))}</i>",
                    styles["body"],
                )
            )

    # 3. Destination Recommendations
    dest_section = plan_data.get("destinations")
    if dest_section and dest_section.get("destinations"):
        story.append(Paragraph("2. Destination Recommendations", styles["h2"]))
        if dest_section.get("seasonal_notes"):
            story.append(Paragraph(f"<i>Seasonal Guidance: {_safe(dest_section['seasonal_notes'])}</i>", styles["muted"]))
        for idx, dest in enumerate(dest_section["destinations"], start=1):
            badge = " (Primary Selection)" if idx == 1 else ""
            story.append(
                Paragraph(
                    f"{idx}. {_safe(dest.get('name'))} — {_safe(dest.get('country_or_region'))}{badge}",
                    styles["h3"],
                )
            )
            story.append(Paragraph(_safe(dest.get("description")), styles["body"]))
            story.append(
                Paragraph(
                    f"<b>Top Attractions:</b> {_safe(', '.join(dest.get('recommended_attractions', [])))}",
                    styles["body"],
                )
            )
            story.append(
                Paragraph(
                    f"<b>Best Time to Visit:</b> {_safe(dest.get('best_time_to_visit'))}<br/>"
                    f"<b>Why Recommended:</b> {_safe(dest.get('reason_for_recommendation'))}",
                    styles["body"],
                )
            )

    # 4. Budget Breakdown
    budget_section = plan_data.get("budget")
    if budget_section:
        story.append(Paragraph("3. Smart Budget Intelligence", styles["h2"]))
        b_sym = budget_section.get("currency_symbol", sym)
        remaining = float(budget_section.get("remaining_budget", 0))
        remaining_label = (
            f"+{b_sym}{remaining:,.2f} Under Budget"
            if remaining >= 0
            else f"-{b_sym}{abs(remaining):,.2f} Over Budget"
        )
        summary_strip = Table(
            [
                [
                    Paragraph("<b>User Budget</b>", styles["table_hdr"]),
                    Paragraph("<b>Estimated Total</b>", styles["table_hdr"]),
                    Paragraph("<b>Balance</b>", styles["table_hdr"]),
                    Paragraph("<b>Per Traveler</b>", styles["table_hdr"]),
                ],
                [
                    Paragraph(_safe(f"{b_sym}{float(budget_section.get('user_budget', 0)):,.2f}"), styles["table_cell"]),
                    Paragraph(_safe(f"{b_sym}{float(budget_section.get('total_estimated_cost', 0)):,.2f}"), styles["table_cell"]),
                    Paragraph(_safe(remaining_label), styles["table_cell"]),
                    Paragraph(_safe(f"{b_sym}{float(budget_section.get('per_person_cost', 0)):,.2f}"), styles["table_cell"]),
                ],
            ],
            colWidths=[43.5 * mm] * 4,
        )
        summary_strip.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), TURQUOISE),
                    ("BACKGROUND", (0, 1), (-1, 1), TURQUOISE_LIGHT),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(summary_strip)
        story.append(Spacer(1, 6))

        breakdown_rows = [
            [
                Paragraph("Category", styles["table_hdr"]),
                Paragraph("Calculation Basis", styles["table_hdr"]),
                Paragraph("Share", styles["table_hdr"]),
                Paragraph("Estimate", styles["table_hdr"]),
            ]
        ]
        for item in budget_section.get("category_breakdown", []):
            breakdown_rows.append(
                [
                    Paragraph(_safe(item.get("category")), styles["table_cell"]),
                    Paragraph(_safe(item.get("formula_explanation")), styles["table_cell"]),
                    Paragraph(_safe(f"{item.get('percentage', 0)}%"), styles["table_cell"]),
                    Paragraph(_safe(f"{b_sym}{float(item.get('amount', 0)):,.2f}"), styles["table_cell"]),
                ]
            )
        breakdown_table = Table(breakdown_rows, colWidths=[40 * mm, 82 * mm, 20 * mm, 32 * mm])
        breakdown_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY_MID),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, IVORY]),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(breakdown_table)
        story.append(Spacer(1, 5))

        if budget_section.get("cost_saving_suggestions"):
            story.append(Paragraph("Cost-Saving Recommendations", styles["h3"]))
            for tip in budget_section["cost_saving_suggestions"]:
                story.append(Paragraph(f"• {_safe(tip)}", styles["body"]))

    # 5. Accommodation Recommendations
    hotel_section = plan_data.get("hotels")
    if hotel_section and hotel_section.get("recommendations"):
        story.append(Paragraph("4. Accommodation Recommendations", styles["h2"]))
        story.append(Paragraph(_safe(hotel_section.get("general_disclaimer", "")), styles["notice"]))
        story.append(Spacer(1, 4))
        for rec in hotel_section["recommendations"]:
            story.append(
                Paragraph(
                    f"<b>{_safe(rec.get('name'))}</b> — {_safe(rec.get('accommodation_type'))} "
                    f"({_safe(rec.get('location'))})",
                    styles["h3"],
                )
            )
            story.append(
                Paragraph(
                    f"<b>Estimated Price Range:</b> {_safe(rec.get('estimated_price_range'))}<br/>"
                    f"<b>Key Features:</b> {_safe(', '.join(rec.get('key_features', [])))}<br/>"
                    f"<b>Why Chosen:</b> {_safe(rec.get('reason_for_recommendation'))}<br/>"
                    f"<i>{_safe(rec.get('verification_disclaimer'))}</i>",
                    styles["body"],
                )
            )

    # 6. Day-Wise Itinerary
    itinerary_section = plan_data.get("itinerary")
    if itinerary_section and itinerary_section.get("days"):
        story.append(Paragraph("5. Day-Wise Travel Itinerary", styles["h2"]))
        if itinerary_section.get("pacing_summary"):
            story.append(Paragraph(_safe(itinerary_section["pacing_summary"]), styles["muted"]))
        for day in itinerary_section["days"]:
            story.append(
                Paragraph(
                    f"Day {day.get('day_number')} ({_safe(day.get('date'))}) — {_safe(day.get('theme'))}",
                    styles["h3"],
                )
            )
            day_table_rows = [
                [
                    Paragraph("<b>Morning</b>", styles["table_cell"]),
                    Paragraph(_safe("; ".join(day.get("morning_activities", []))), styles["table_cell"]),
                ],
                [
                    Paragraph("<b>Afternoon</b>", styles["table_cell"]),
                    Paragraph(_safe("; ".join(day.get("afternoon_activities", []))), styles["table_cell"]),
                ],
                [
                    Paragraph("<b>Evening</b>", styles["table_cell"]),
                    Paragraph(_safe("; ".join(day.get("evening_activities", []))), styles["table_cell"]),
                ],
                [
                    Paragraph("<b>Food Ideas</b>", styles["table_cell"]),
                    Paragraph(_safe("; ".join(day.get("food_suggestions", []))), styles["table_cell"]),
                ],
                [
                    Paragraph("<b>Tips & Pacing</b>", styles["table_cell"]),
                    Paragraph(
                        _safe("; ".join(day.get("travel_tips", [])))
                        + f"<br/><i>{_safe(day.get('relaxation_note', ''))}</i>",
                        styles["table_cell"],
                    ),
                ],
            ]
            day_table = Table(day_table_rows, colWidths=[28 * mm, 146 * mm])
            day_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), TURQUOISE_LIGHT),
                        ("BACKGROUND", (1, 0), (1, -1), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(day_table)
            story.append(Spacer(1, 6))

        if itinerary_section.get("general_travel_tips"):
            story.append(Paragraph("6. General Travel Tips", styles["h2"]))
            for tip in itinerary_section["general_travel_tips"]:
                story.append(Paragraph(f"• {_safe(tip)}", styles["body"]))

    doc.build(story, onFirstPage=_draw_page_chrome, onLaterPages=_draw_page_chrome)
    return output_path
