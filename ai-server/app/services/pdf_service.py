from __future__ import annotations

from io import BytesIO
from datetime import datetime
from typing import Any
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from xml.sax.saxutils import escape


def _clean(value: Any) -> str:
    """Convert arbitrary report values to safe printable text."""
    if value is None:
        return "Not provided"
    if isinstance(value, (dict, list)):
        return str(value)
    return str(value)


def _paragraph_text(value: Any) -> str:
    # Escape HTML because ReportLab Paragraph interprets a small markup language.
    text = escape(_clean(value))
    return text.replace("\n", "<br/>")


def _find_value(data: dict, *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in data and data[key] not in (None, ""):
            return data[key]
    return default


def _section_items(report: dict) -> list[tuple[str, Any]]:
    """Map the analysis report into structured, readable sections in a clean order."""
    preferred = [
        ("Executive Summary", ("executive_summary", "summary", "overview", "description")),
        ("Project Overview", ("project_overview",)),
        ("Project Architecture", ("architecture", "project_architecture")),
        ("Technology Stack", ("tech_stack", "technology_stack", "technologies")),
        ("Security Vulnerabilities", ("security_observations", "security_findings", "security_issues", "security")),
        ("Code Quality & Findings", ("findings", "code_quality", "quality")),
        ("Performance Observations", ("performance_observations", "performance")),
        ("Recommendations", ("recommendations", "improvements", "suggestions")),
        ("Positive Highlights", ("positives", "strengths")),
        ("Dependencies", ("dependencies", "dependency_analysis")),
        ("Test Results", ("test_results", "testing")),
        ("Files Analyzed & Responsibilities", ("file_responsibilities", "files_analyzed", "analyzed_files")),
        ("Conclusion", ("conclusion",)),
    ]
    used = set()
    result = []
    for title, aliases in preferred:
        for key in aliases:
            if key in report and report[key] not in (None, "", [], {}):
                result.append((title, report[key]))
                used.add(key)
                break

    ignored = {
        "id", "analysis_id", "repository_url", "repo_url", "github_url",
        "repository", "repo_name", "project_name", "name", "score",
        "quality_score", "code_quality_score", "created_at", "timestamp", "status",
        "source_type", "updated_at", "error", "scan_metadata"
    }
    for key, value in report.items():
        if key not in used and key not in ignored and value not in (None, "", [], {}):
            title = re.sub(r"[_\-]+", " ", key).strip().title()
            result.append((title or "Details", value))
    return result


def _render_value(value: Any, styles) -> list:
    flowables = []
    if isinstance(value, list):
        if not value:
            return [Paragraph("No items reported.", styles["BodyText"])]
        for item in value:
            if isinstance(item, dict):
                heading = _find_value(item, "title", "name", "file", "issue", "category")
                if heading:
                    flowables.append(Paragraph(f"<b>{_paragraph_text(heading)}</b>", styles["BodyText"]))
                for k, v in item.items():
                    if k in ("title", "name", "file", "issue", "category"):
                        continue
                    flowables.append(Paragraph(
                        f"<b>{_paragraph_text(k.replace('_', ' ').title())}:</b> {_paragraph_text(v)}",
                        styles["BodyText"]
                    ))
                flowables.append(Spacer(1, 4))
            else:
                flowables.append(Paragraph("• " + _paragraph_text(item), styles["BodyText"]))
                flowables.append(Spacer(1, 3))
        return flowables

    if isinstance(value, dict):
        for k, v in value.items():
            label = k.replace("_", " ").replace("-", " ").title()
            if isinstance(v, (dict, list)):
                flowables.append(Paragraph(f"<b>{_paragraph_text(label)}</b>", styles["BodyText"]))
                flowables.extend(_render_value(v, styles))
            else:
                flowables.append(Paragraph(
                    f"<b>{_paragraph_text(label)}:</b> {_paragraph_text(v)}",
                    styles["BodyText"]
                ))
            flowables.append(Spacer(1, 3))
        return flowables

    return [Paragraph(_paragraph_text(value), styles["BodyText"])]


def generate_analysis_pdf(report: dict[str, Any]) -> bytes:
    """
    Generate a polished A4 PDF from a structured Zyro repository-analysis report.
    Returns PDF bytes; does not write temporary files to disk.
    """
    if not isinstance(report, dict) or not report:
        raise ValueError("A non-empty analysis report object is required.")

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=str(_find_value(report, "project_name", "repo_name", "name", default="Zyro Code Analysis Report")),
        author="Zyro — AI Developer Workflow",
        subject="Repository analysis report",
    )

    base = getSampleStyleSheet()
    styles = {
        "Title": ParagraphStyle(
            "ZyroTitle", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=21, leading=26, alignment=TA_LEFT,
            textColor=colors.HexColor("#111111"), spaceAfter=5
        ),
        "Subtitle": ParagraphStyle(
            "ZyroSubtitle", parent=base["Normal"], fontName="Helvetica",
            fontSize=8, leading=12, textColor=colors.HexColor("#666666"),
            spaceAfter=12
        ),
        "Section": ParagraphStyle(
            "ZyroSection", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=12, leading=16, textColor=colors.HexColor("#111111"),
            spaceBefore=12, spaceAfter=6, keepWithNext=True
        ),
        "BodyText": ParagraphStyle(
            "ZyroBody", parent=base["BodyText"], fontName="Helvetica",
            fontSize=9, leading=14, textColor=colors.HexColor("#292929"),
            spaceAfter=5, splitLongWords=True
        ),
        "Small": ParagraphStyle(
            "ZyroSmall", parent=base["Normal"], fontName="Helvetica",
            fontSize=8, leading=11, textColor=colors.HexColor("#666666")
        ),
    }

    project = _find_value(report, "project_name", "repo_name", "name", default="Repository Analysis")
    repo_url = _find_value(report, "repository_url", "repo_url", "github_url", default="")
    score = _find_value(report, "code_quality_score", "quality_score", "score", default=None)
    created = _find_value(report, "created_at", "timestamp", default=datetime.now().strftime("%d %b %Y, %I:%M %p"))

    story = [
        Paragraph("ZYRO — CODE ANALYSIS REPORT", styles["Subtitle"]),
        Paragraph(_paragraph_text(project), styles["Title"]),
        Paragraph(
            f"Generated: {_paragraph_text(created)}"
            + (f" &nbsp;&nbsp; | &nbsp;&nbsp; Repository: {_paragraph_text(repo_url)}" if repo_url else ""),
            styles["Small"]
        ),
        Spacer(1, 8),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#222222")),
        Spacer(1, 12),
    ]

    if score is not None:
        score_text = _clean(score)
        if isinstance(score, (int, float)) and score <= 10:
            score_text = f"{score}/10"
        score_table = Table(
            [[Paragraph(f"<b>{_paragraph_text(score_text)}</b>", ParagraphStyle(
                "Score", parent=styles["Title"], fontSize=19, leading=23
            )), Paragraph("CODE QUALITY SCORE", styles["Small"])]],
            colWidths=[42 * mm, 110 * mm],
            rowHeights=[18 * mm],
        )
        score_table.setStyle(TableStyle([
            ("BOX", (0, 0), (0, 0), 0.8, colors.HexColor("#222222")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.extend([score_table, Spacer(1, 10)])

    for title, value in _section_items(report):
        story.append(KeepTogether([
            Paragraph(_paragraph_text(title), styles["Section"]),
            HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#DDDDDD")),
            Spacer(1, 6),
        ]))
        story.extend(_render_value(value, styles))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#DDDDDD"))
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(18 * mm, 8 * mm, "ZYRO — AI Developer Workflow")
        canvas.drawRightString(A4[0] - 18 * mm, 8 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
