import io
import os
import re
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _sanitize_filename(student_name: str | None) -> str:
    """Convert a candidate name into a safe, bounded filename prefix."""
    raw_name = (student_name or "").strip()
    return re.sub(r"[^A-Za-z0-9_-]+", "_", raw_name).strip("_-")[:50] or "Student"


def _save_unique_file(
    student_name: str | None,
    payload: bytes,
    extension: str,
    output_dir: str = "reports",
) -> str:
    """Write payload to a unique timestamped file under output_dir and return its path."""
    safe_name = _sanitize_filename(student_name)
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"{safe_name}_interview_report_{timestamp}"

    counter = 0
    while True:
        suffix = f"_{counter}" if counter else ""
        filepath = os.path.join(output_dir, f"{base_name}{suffix}.{extension}")
        try:
            with open(filepath, "xb") as report_file:
                report_file.write(payload)
            return filepath
        except FileExistsError:
            counter += 1


def save_report(
    student_name: str | None,
    report: str | None,
    output_dir: str = "reports",
) -> str:
    """Save a plain-text interview report to a unique UTF-8 file and return its path."""
    report_text = "" if report is None else str(report)
    return _save_unique_file(student_name, report_text.encode("utf-8"), "txt", output_dir=output_dir)


def _xml_text(text: Any) -> str:
    """Escape text for ReportLab Paragraph XML and preserve newlines."""
    return escape("" if text is None else str(text)).replace("\n", "<br/>")


def generate_pdf_report(report_data: dict[str, Any]) -> bytes:
    """Render structured interview report data as a styled PDF document and return its bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"SmartHire Interview Report - {report_data.get('student_name', 'Student')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyTextClean",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "BulletClean",
        parent=body_style,
        leftIndent=14,
        spaceAfter=3,
    )

    story: list[Any] = []
    student_name = str(report_data.get("student_name") or "Student")
    timestamp = str(report_data.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    final_score = report_data.get("final_score")
    band = str(report_data.get("performance_band") or "Not Evaluated")
    score_text = f"{final_score}/10 ({band})" if final_score is not None else "N/A"

    story.append(Paragraph("SmartHire AI Mock Interview Report", title_style))
    story.append(Paragraph(f"Generated for {_xml_text(student_name)} on {_xml_text(timestamp)}", subtitle_style))

    summary_rows = [
        ["Candidate", _xml_text(student_name), "Final Score", _xml_text(score_text)],
        [
            "Questions Answered",
            str(report_data.get("total_questions", 0)),
            "Adaptive Follow-ups",
            str(report_data.get("followup_count", 0)),
        ],
    ]
    summary_table = Table(
        [
            [Paragraph(f"<b>{c}</b>" if i % 2 == 0 else c, body_style) for i, c in enumerate(row)]
            for row in summary_rows
        ],
        colWidths=[1.35 * inch, 2.15 * inch, 1.45 * inch, 2.15 * inch],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 10))

    exec_summary = (report_data.get("executive_summary") or "").strip()
    if exec_summary:
        story.append(Paragraph("Executive Summary", section_style))
        story.append(Paragraph(_xml_text(exec_summary), body_style))

    topic_scores = report_data.get("topic_scores") or {}
    if topic_scores:
        story.append(Paragraph("Topic Score Breakdown", section_style))
        topic_rows = [["Topic", "Average Score"]] + [
            [str(topic), f"{score}/10"] for topic, score in topic_scores.items()
        ]
        topic_table = Table(topic_rows, colWidths=[4.8 * inch, 2.3 * inch])
        topic_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#FFFFFF")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(topic_table)

    for heading, key, prefix in (
        ("Overall Strengths", "overall_strengths", "+"),
        ("Overall Weaknesses & Gaps", "overall_weaknesses", "-"),
        ("Study Recommendations", "study_recommendations", "•"),
    ):
        items = report_data.get(key) or []
        if items:
            story.append(Paragraph(heading, section_style))
            for item in items:
                story.append(Paragraph(f"{prefix} {_xml_text(item)}", bullet_style))

    history = report_data.get("history") or []
    if history:
        story.append(Spacer(1, 6))
        story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#CBD5E1")))
        story.append(Paragraph("Question-by-Question Evaluation", section_style))

        for idx, entry in enumerate(history, start=1):
            tag = " [Follow-up]" if entry.get("is_followup") else ""
            score_val = entry.get("score")
            q_score = f"{score_val}/10" if score_val is not None else "N/A"
            story.append(
                Paragraph(
                    f"<b>Q{idx} [{_xml_text(entry.get('topic'))}]{tag} — Score: {_xml_text(q_score)}</b>",
                    body_style,
                )
            )
            story.append(Paragraph(f"<b>Question:</b> {_xml_text(entry.get('question'))}", body_style))
            story.append(Paragraph(f"<b>Answer:</b> {_xml_text(entry.get('answer'))}", body_style))

            if entry.get("evaluation_failed"):
                story.append(Paragraph("<b>Evaluation:</b> Unavailable (LLM error).", body_style))
            else:
                for label, items in (
                    ("Strengths", entry.get("strengths") or []),
                    ("Weaknesses", entry.get("weaknesses") or []),
                    ("Missing Points", entry.get("missing_points") or []),
                ):
                    if items:
                        joined = "; ".join(str(x) for x in items)
                        story.append(Paragraph(f"<b>{label}:</b> {_xml_text(joined)}", body_style))
                ideal = (entry.get("ideal_answer") or "").strip()
                if ideal:
                    story.append(Paragraph(f"<b>Ideal Answer:</b> {_xml_text(ideal)}", body_style))
            story.append(Spacer(1, 8))

    doc.build(story)
    return buffer.getvalue()


def save_pdf_report(
    student_name: str | None,
    report_data: dict[str, Any],
    output_dir: str = "reports",
) -> str:
    """Generate and save a PDF interview report to disk and return its path."""
    pdf_bytes = generate_pdf_report(report_data)
    return _save_unique_file(student_name, pdf_bytes, "pdf", output_dir=output_dir)
