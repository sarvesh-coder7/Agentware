import io
from datetime import datetime
from typing import Dict, List, Optional, Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable, PageBreak, KeepTogether,
    NextPageTemplate,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.lib.colors import HexColor, black, white, grey


# ─── Monochrome palette ────────────────────────────────────────────────────────
COL_BLACK = HexColor("#0D0D0D")
COL_DARK = HexColor("#1A1A2E")
COL_MID = HexColor("#4A4A6A")
COL_LIGHT = HexColor("#9B9BB4")
COL_VERY_LIGHT = HexColor("#E8E8F0")
COL_WHITE = HexColor("#FFFFFF")
COL_ACCENT = HexColor("#2D2D5E")

SEVERITY_COLORS = {
    "Critical": HexColor("#111111"),
    "High": HexColor("#333333"),
    "Medium": HexColor("#666666"),
    "Low": HexColor("#999999"),
}
SEVERITY_TEXT_COLORS = {
    "Critical": COL_WHITE,
    "High": COL_WHITE,
    "Medium": COL_WHITE,
    "Low": COL_BLACK,
}


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "DevflowTitle",
            fontName="Helvetica-Bold",
            fontSize=28,
            textColor=COL_WHITE,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "DevflowSubtitle",
            fontName="Helvetica",
            fontSize=12,
            textColor=COL_VERY_LIGHT,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "h1": ParagraphStyle(
            "DevflowH1",
            fontName="Helvetica-Bold",
            fontSize=16,
            textColor=COL_DARK,
            spaceBefore=16,
            spaceAfter=6,
            borderPad=4,
        ),
        "h2": ParagraphStyle(
            "DevflowH2",
            fontName="Helvetica-Bold",
            fontSize=13,
            textColor=COL_ACCENT,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "DevflowBody",
            fontName="Helvetica",
            fontSize=10,
            textColor=COL_BLACK,
            leading=14,
            spaceAfter=6,
            alignment=TA_JUSTIFY,
        ),
        "body_small": ParagraphStyle(
            "DevflowBodySmall",
            fontName="Helvetica",
            fontSize=9,
            textColor=COL_MID,
            leading=12,
        ),
        "bullet": ParagraphStyle(
            "DevflowBullet",
            fontName="Helvetica",
            fontSize=10,
            textColor=COL_BLACK,
            leading=14,
            leftIndent=12,
            bulletIndent=0,
            spaceAfter=3,
        ),
        "code": ParagraphStyle(
            "DevflowCode",
            fontName="Courier",
            fontSize=8,
            textColor=COL_MID,
            leading=11,
            backColor=COL_VERY_LIGHT,
            leftIndent=8,
            rightIndent=8,
            borderPad=4,
        ),
        "toc": ParagraphStyle(
            "DevflowTOC",
            fontName="Helvetica",
            fontSize=10,
            textColor=COL_ACCENT,
            leading=16,
        ),
        "score": ParagraphStyle(
            "DevflowScore",
            fontName="Helvetica-Bold",
            fontSize=36,
            textColor=COL_DARK,
            alignment=TA_CENTER,
        ),
        "table_header": ParagraphStyle(
            "DevflowTableHeader",
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=COL_WHITE,
        ),
        "table_cell": ParagraphStyle(
            "DevflowTableCell",
            fontName="Helvetica",
            fontSize=9,
            textColor=COL_BLACK,
            leading=12,
        ),
    }


class DevflowDocTemplate(BaseDocTemplate):
    def __init__(self, buffer, **kwargs):
        super().__init__(buffer, **kwargs)
        self.page_width, self.page_height = A4
        self._setup_templates()

    def _setup_templates(self):
        margin = 2 * cm
        frame_cover = Frame(0, 0, self.page_width, self.page_height, id="cover")
        frame_body = Frame(
            margin, margin + 1.5 * cm,
            self.page_width - 2 * margin,
            self.page_height - 2 * margin - 1.5 * cm,
            id="body",
        )
        self.addPageTemplates([
            PageTemplate(id="cover", frames=[frame_cover], onPage=_cover_page_bg),
            PageTemplate(id="normal", frames=[frame_body], onPage=_normal_page),
        ])

    def afterFlowable(self, flowable):
        if hasattr(flowable, "toc_entry"):
            level, text, pagenum = flowable.toc_entry
            self.notify("TOCEntry", (level, text, self.page, None))


def _cover_page_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    # Dark header band
    canvas.setFillColor(COL_DARK)
    canvas.rect(0, h * 0.55, w, h * 0.45, fill=1, stroke=0)
    # Light bottom
    canvas.setFillColor(COL_VERY_LIGHT)
    canvas.rect(0, 0, w, h * 0.55, fill=1, stroke=0)
    # Accent strip
    canvas.setFillColor(COL_MID)
    canvas.rect(0, h * 0.55 - 4, w, 4, fill=1, stroke=0)
    canvas.restoreState()


def _normal_page(canvas, doc):
    canvas.saveState()
    w, h = A4
    # Header line
    canvas.setStrokeColor(COL_VERY_LIGHT)
    canvas.setLineWidth(0.5)
    canvas.line(2 * cm, h - 1.5 * cm, w - 2 * cm, h - 1.5 * cm)
    # Header text
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(COL_LIGHT)
    canvas.drawString(2 * cm, h - 1.2 * cm, "DEVFLOW — Code Analysis Report")
    canvas.drawRightString(w - 2 * cm, h - 1.2 * cm, datetime.utcnow().strftime("%B %d, %Y"))
    # Footer
    canvas.line(2 * cm, 1.5 * cm, w - 2 * cm, 1.5 * cm)
    canvas.drawString(2 * cm, 0.9 * cm, "Confidential — Generated by DEVFLOW")
    canvas.drawRightString(w - 2 * cm, 0.9 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _hr(styles: Dict) -> HRFlowable:
    return HRFlowable(width="100%", thickness=1, color=COL_VERY_LIGHT, spaceAfter=8, spaceBefore=4)


def _section_heading(text: str, styles: Dict, level: int = 1) -> List:
    style_key = "h1" if level == 1 else "h2"
    p = Paragraph(text, styles[style_key])
    p.toc_entry = (level - 1, text, 0)
    return [p, _hr(styles)]


def _bullet_list(items: List[str], styles: Dict) -> List:
    flowables = []
    for item in items:
        clean = str(item).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        flowables.append(Paragraph(f"• {clean}", styles["bullet"]))
    return flowables


def _kv_table(rows: List[tuple], styles: Dict) -> Table:
    data = [[Paragraph(str(k), styles["table_header"]), Paragraph(str(v), styles["table_cell"])] for k, v in rows]
    t = Table(data, colWidths=[5 * cm, None])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), COL_ACCENT),
        ("TEXTCOLOR", (0, 0), (0, -1), COL_WHITE),
        ("BACKGROUND", (1, 0), (1, -1), COL_WHITE),
        ("GRID", (0, 0), (-1, -1), 0.5, COL_VERY_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def generate_pdf(analysis_data: Dict) -> bytes:
    """
    Generate a professional PDF report for a DEVFLOW analysis.
    Returns raw PDF bytes.
    """
    buffer = io.BytesIO()
    doc = DevflowDocTemplate(
        buffer,
        pagesize=A4,
        title=f"DEVFLOW Report — {analysis_data.get('project_name', 'Unknown')}",
        author="DEVFLOW",
        subject="Code Analysis Report",
    )
    styles = _styles()

    report = analysis_data.get("report") or {}
    if not isinstance(report, dict):
        # Handle case where report is a Pydantic model or other object
        try:
            report = report.model_dump() if hasattr(report, "model_dump") else dict(report)
        except Exception:
            report = {}

    project_name = analysis_data.get("project_name") or report.get("project_name", "Unknown Project")
    created_at = analysis_data.get("created_at", datetime.utcnow().isoformat())
    if isinstance(created_at, str):
        try:
            dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            date_str = dt.strftime("%B %d, %Y")
        except Exception:
            date_str = created_at
    else:
        date_str = str(created_at)

    story = []

    # ─── COVER PAGE ─────────────────────────────────────────────────────────
    story.append(NextPageTemplate("cover"))
    story.append(Spacer(1, 6 * cm))
    story.append(Paragraph("DEVFLOW", styles["title"]))
    story.append(Paragraph("Code Analysis Report", styles["subtitle"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(f"◆", styles["subtitle"]))
    story.append(Spacer(1, 2.5 * cm))

    # Cover info box
    cover_data = [
        [Paragraph("PROJECT", styles["table_header"]), Paragraph(project_name, styles["body"])],
        [Paragraph("DATE", styles["table_header"]), Paragraph(date_str, styles["body"])],
        [Paragraph("STATUS", styles["table_header"]), Paragraph(analysis_data.get("status", "complete").upper(), styles["body"])],
        [Paragraph("SOURCE", styles["table_header"]), Paragraph(analysis_data.get("source_type", "github").upper(), styles["body"])],
    ]
    cover_table = Table(cover_data, colWidths=[4 * cm, 11 * cm])
    cover_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), COL_MID),
        ("BACKGROUND", (1, 0), (1, -1), COL_WHITE),
        ("TEXTCOLOR", (0, 0), (0, -1), COL_WHITE),
        ("TEXTCOLOR", (1, 0), (1, -1), COL_BLACK),
        ("GRID", (0, 0), (-1, -1), 0.5, COL_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(cover_table)
    story.append(PageBreak())

    # ─── BODY PAGES ─────────────────────────────────────────────────────────
    story.append(NextPageTemplate("normal"))

    # ─── EXECUTIVE SUMMARY ──────────────────────────────────────────────────
    story.extend(_section_heading("Executive Summary", styles, 1))

    exec_summary = report.get("executive_summary", "No summary available.")
    story.append(Paragraph(str(exec_summary).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), styles["body"]))
    story.append(Spacer(1, 0.4 * cm))

    # Quality score highlight
    score = report.get("code_quality_score", 0)
    try:
        score = int(score)
    except Exception:
        score = 0
    score_data = [[
        Paragraph("CODE QUALITY SCORE", styles["table_header"]),
        Paragraph(f"{score} / 10", styles["score"]),
        Paragraph(
            "Excellent" if score >= 8 else "Good" if score >= 6 else "Fair" if score >= 4 else "Poor",
            styles["h2"]
        ),
    ]]
    score_table = Table(score_data, colWidths=[5 * cm, 4 * cm, 6 * cm])
    score_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), COL_DARK),
        ("BACKGROUND", (1, 0), (1, 0), COL_VERY_LIGHT),
        ("BACKGROUND", (2, 0), (2, 0), COL_VERY_LIGHT),
        ("TEXTCOLOR", (0, 0), (0, 0), COL_WHITE),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, COL_LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(KeepTogether([score_table, Spacer(1, 0.4 * cm)]))

    # ─── PROJECT OVERVIEW ───────────────────────────────────────────────────
    story.extend(_section_heading("Project Overview", styles, 1))
    overview = report.get("project_overview", "")
    if overview:
        story.append(Paragraph(str(overview).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), styles["body"]))

    # ─── TECH STACK ─────────────────────────────────────────────────────────
    story.extend(_section_heading("Technology Stack", styles, 1))
    ts = report.get("tech_stack", {})
    if isinstance(ts, dict):
        ts_rows = []
        if ts.get("languages"):
            ts_rows.append(("Languages", ", ".join(ts["languages"])))
        if ts.get("frameworks"):
            ts_rows.append(("Frameworks", ", ".join(ts["frameworks"])))
        if ts.get("databases"):
            ts_rows.append(("Databases", ", ".join(ts["databases"])))
        if ts.get("tools"):
            ts_rows.append(("Tools & DevOps", ", ".join(ts["tools"])))
        if ts_rows:
            story.append(_kv_table(ts_rows, styles))
        else:
            story.append(Paragraph("No technology stack information available.", styles["body"]))
    story.append(Spacer(1, 0.3 * cm))

    # ─── ARCHITECTURE ───────────────────────────────────────────────────────
    arch = report.get("architecture", "")
    if arch:
        story.extend(_section_heading("Architecture", styles, 1))
        story.append(Paragraph(str(arch).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), styles["body"]))

    # ─── FILE RESPONSIBILITIES ───────────────────────────────────────────────
    file_resp = report.get("file_responsibilities", [])
    if file_resp:
        story.extend(_section_heading("File Structure & Responsibilities", styles, 1))
        fr_data = [[
            Paragraph("File", styles["table_header"]),
            Paragraph("Purpose", styles["table_header"]),
        ]]
        for fr in file_resp[:25]:
            if isinstance(fr, dict):
                file_path = str(fr.get("file", "")).replace("&", "&amp;")
                purpose = str(fr.get("purpose", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                fr_data.append([
                    Paragraph(file_path, styles["code"]),
                    Paragraph(purpose, styles["table_cell"]),
                ])
        fr_table = Table(fr_data, colWidths=[6 * cm, 10 * cm])
        fr_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COL_DARK),
            ("TEXTCOLOR", (0, 0), (-1, 0), COL_WHITE),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COL_WHITE, COL_VERY_LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.5, COL_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(fr_table)
        story.append(Spacer(1, 0.3 * cm))

    # ─── FINDINGS ───────────────────────────────────────────────────────────
    findings = report.get("findings", [])
    if not findings:
        findings = analysis_data.get("findings", [])
    if findings:
        story.append(PageBreak())
        story.extend(_section_heading("Findings & Issues", styles, 1))

        # Summary count by severity
        severity_counts: Dict[str, int] = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
        for f in findings:
            if isinstance(f, dict):
                sev = f.get("severity", "Medium")
                if sev in severity_counts:
                    severity_counts[sev] += 1

        sev_data = [[
            Paragraph(sev, ParagraphStyle(
                f"sev_{sev}",
                fontName="Helvetica-Bold",
                fontSize=10,
                textColor=SEVERITY_TEXT_COLORS.get(sev, COL_BLACK),
                alignment=TA_CENTER,
            )),
            Paragraph(str(count), ParagraphStyle(
                f"sevcount_{sev}",
                fontName="Helvetica-Bold",
                fontSize=18,
                textColor=SEVERITY_TEXT_COLORS.get(sev, COL_BLACK),
                alignment=TA_CENTER,
            )),
        ] for sev, count in severity_counts.items()]

        sev_summary = Table(
            [sev_data],
            colWidths=[4 * cm] * 4,
        )
        sev_colors = [SEVERITY_COLORS.get(sev, COL_MID) for sev in severity_counts.keys()]
        sev_summary.setStyle(TableStyle([
            ("BACKGROUND", (i, 0), (i, 0), sev_colors[i]) for i in range(4)
        ] + [
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 1, COL_WHITE),
        ]))
        story.append(sev_summary)
        story.append(Spacer(1, 0.4 * cm))

        # Individual findings
        for idx, finding in enumerate(findings, 1):
            if not isinstance(finding, dict):
                continue
            severity = finding.get("severity", "Medium")
            sev_color = SEVERITY_COLORS.get(severity, COL_MID)
            sev_text_color = SEVERITY_TEXT_COLORS.get(severity, COL_WHITE)

            title = str(finding.get("title", f"Finding {idx}")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            description = str(finding.get("description", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            impact = str(finding.get("impact", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            recommendation = str(finding.get("recommendation", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            file_path = str(finding.get("file_path") or "").replace("&", "&amp;")
            line_num = finding.get("line_number")

            finding_elements = []

            # Finding header row
            header_data = [[
                Paragraph(f"{idx}. {title}", ParagraphStyle(
                    "fh",
                    fontName="Helvetica-Bold",
                    fontSize=10,
                    textColor=COL_WHITE,
                )),
                Paragraph(severity, ParagraphStyle(
                    "fs",
                    fontName="Helvetica-Bold",
                    fontSize=9,
                    textColor=sev_text_color,
                    alignment=TA_CENTER,
                )),
            ]]
            header_table = Table(header_data, colWidths=[13 * cm, 3 * cm])
            header_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (0, 0), COL_DARK),
                ("BACKGROUND", (1, 0), (1, 0), sev_color),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]))
            finding_elements.append(header_table)

            # Details table
            detail_rows = []
            if file_path:
                loc_text = file_path
                if line_num:
                    loc_text += f" (line {line_num})"
                detail_rows.append(("Location", loc_text))
            if description:
                detail_rows.append(("Description", description))
            if impact:
                detail_rows.append(("Impact", impact))
            if recommendation:
                detail_rows.append(("Recommendation", recommendation))

            if detail_rows:
                det_data = [
                    [
                        Paragraph(k, styles["table_header"]),
                        Paragraph(v, styles["table_cell"]),
                    ]
                    for k, v in detail_rows
                ]
                det_table = Table(det_data, colWidths=[4 * cm, 12 * cm])
                det_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (0, -1), COL_ACCENT),
                    ("TEXTCOLOR", (0, 0), (0, -1), COL_WHITE),
                    ("BACKGROUND", (1, 0), (1, -1), COL_WHITE),
                    ("GRID", (0, 0), (-1, -1), 0.5, COL_VERY_LIGHT),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]))
                finding_elements.append(det_table)

            finding_elements.append(Spacer(1, 0.3 * cm))
            story.append(KeepTogether(finding_elements))

    # ─── SECURITY OBSERVATIONS ──────────────────────────────────────────────
    sec_obs = report.get("security_observations", [])
    if sec_obs:
        story.extend(_section_heading("Security Observations", styles, 1))
        story.extend(_bullet_list([str(o) for o in sec_obs], styles))

    # ─── PERFORMANCE OBSERVATIONS ───────────────────────────────────────────
    perf_obs = report.get("performance_observations", [])
    if perf_obs:
        story.extend(_section_heading("Performance Observations", styles, 1))
        story.extend(_bullet_list([str(o) for o in perf_obs], styles))

    # ─── DEPENDENCIES ───────────────────────────────────────────────────────
    deps = report.get("dependencies", [])
    if deps:
        story.extend(_section_heading("Dependencies", styles, 1))
        dep_data = [[
            Paragraph("Package", styles["table_header"]),
            Paragraph("Version", styles["table_header"]),
            Paragraph("Notes", styles["table_header"]),
        ]]
        for dep in deps[:30]:
            if isinstance(dep, dict):
                concern = dep.get("concern") or ""
                dep_data.append([
                    Paragraph(str(dep.get("name", "")).replace("&", "&amp;"), styles["table_cell"]),
                    Paragraph(str(dep.get("version") or "—"), styles["table_cell"]),
                    Paragraph(str(concern).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), styles["table_cell"]),
                ])
        dep_table = Table(dep_data, colWidths=[5 * cm, 3 * cm, 8 * cm])
        dep_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COL_DARK),
            ("TEXTCOLOR", (0, 0), (-1, 0), COL_WHITE),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COL_WHITE, COL_VERY_LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.5, COL_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(dep_table)
        story.append(Spacer(1, 0.3 * cm))

    # ─── TEST RESULTS ───────────────────────────────────────────────────────
    test_results = report.get("test_results", {})
    if isinstance(test_results, dict) and (test_results.get("framework") or test_results.get("note")):
        story.extend(_section_heading("Testing", styles, 1))
        tr_rows = []
        if test_results.get("framework"):
            tr_rows.append(("Framework", test_results["framework"]))
        tr_rows.append(("Status", test_results.get("status", "not_executed")))
        if test_results.get("note"):
            tr_rows.append(("Notes", test_results["note"]))
        story.append(_kv_table(tr_rows, styles))

    # ─── POSITIVES ──────────────────────────────────────────────────────────
    positives = report.get("positives", [])
    if positives:
        story.extend(_section_heading("What's Done Well", styles, 1))
        story.extend(_bullet_list([str(p) for p in positives], styles))

    # ─── IMPROVEMENTS ───────────────────────────────────────────────────────
    improvements = report.get("improvements", [])
    if improvements:
        story.extend(_section_heading("Suggested Improvements", styles, 1))
        story.extend(_bullet_list([str(i) for i in improvements], styles))

    # ─── RECOMMENDATIONS ────────────────────────────────────────────────────
    recs = report.get("recommendations", [])
    if recs:
        story.extend(_section_heading("Prioritized Recommendations", styles, 1))
        for i, rec in enumerate(recs, 1):
            clean = str(rec).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(f"{i}. {clean}", styles["bullet"]))
        story.append(Spacer(1, 0.3 * cm))

    # ─── CONCLUSION ─────────────────────────────────────────────────────────
    conclusion = report.get("conclusion", "")
    if conclusion:
        story.append(PageBreak())
        story.extend(_section_heading("Conclusion", styles, 1))
        story.append(Paragraph(
            str(conclusion).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
            styles["body"]
        ))

    # ─── FOOTER NOTE ────────────────────────────────────────────────────────
    story.append(Spacer(1, 1 * cm))
    story.append(_hr(styles))
    story.append(Paragraph(
        f"Generated by DEVFLOW on {date_str}. This report is for informational purposes only.",
        styles["body_small"]
    ))

    # Build PDF
    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
