"""Paginated PDF renderer for a normalized Slack conversation archive."""

from __future__ import annotations

import os
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from slack_evidence_exporter.domain.models import ConversationArchive, SlackMessage


def _register_unicode_fonts() -> tuple[str, str]:
    """Register common system fonts when available; otherwise use PDF base fonts."""
    candidates = []
    windir = os.environ.get("WINDIR")
    if windir:
        fonts = Path(windir) / "Fonts"
        candidates.extend(
            [
                (fonts / "segoeui.ttf", fonts / "segoeuib.ttf"),
                (fonts / "arial.ttf", fonts / "arialbd.ttf"),
            ]
        )
    candidates.append(
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        )
    )

    for regular, bold in candidates:
        if regular.is_file() and bold.is_file():
            if "SEERegular" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("SEERegular", str(regular)))
                pdfmetrics.registerFont(TTFont("SEEBold", str(bold)))
                pdfmetrics.registerFontFamily(
                    "SEERegular",
                    normal="SEERegular",
                    bold="SEEBold",
                    italic="SEERegular",
                    boldItalic="SEEBold",
                )
            return "SEERegular", "SEEBold"
    return "Helvetica", "Helvetica-Bold"


def _message_flowables(
    message: SlackMessage,
    body_style: ParagraphStyle,
    meta_style: ParagraphStyle,
) -> list[object]:
    author = escape(message.author_name)
    timestamp = escape(message.timestamp)
    message_id = escape(message.message_id)
    header = Paragraph(f"<b>{author}</b>  |  {timestamp}", body_style)
    metadata_parts = [f"Message ID: {message_id}"]
    if message.is_thread_reply:
        metadata_parts.append(f"Thread parent: {escape(message.thread_ts or '')}")
    if message.permalink:
        metadata_parts.append(f"Permalink: {escape(message.permalink)}")
    metadata = Paragraph("  ·  ".join(metadata_parts), meta_style)

    safe_text = escape(message.text).replace("\n", "<br/>")
    body = Paragraph(safe_text if safe_text else "<i>[Empty message]</i>", body_style)
    result: list[object] = [header, metadata, body]
    if message.attachments:
        result.append(
            Paragraph(f"Attachments recorded: {len(message.attachments)}", meta_style)
        )
    return result


def export_pdf(archive: ConversationArchive, destination: str | Path) -> Path:
    """Render the archive as a paginated A4 PDF without modifying source records."""
    output = Path(destination)
    output.parent.mkdir(parents=True, exist_ok=True)

    regular_font, bold_font = _register_unicode_fonts()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EvidenceTitle",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=17,
        leading=21,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#202124"),
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "EvidenceMeta",
        parent=styles["Normal"],
        fontName=regular_font,
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#5F6368"),
        spaceAfter=3,
        wordWrap="LTR",
    )
    body_style = ParagraphStyle(
        "EvidenceBody",
        parent=styles["BodyText"],
        fontName=regular_font,
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#202124"),
        spaceAfter=5,
        wordWrap="LTR",
    )

    story: list[object] = [
        Paragraph("Slack Conversation Export", title_style),
        Paragraph(f"Workspace: {escape(archive.workspace_name)}", meta_style),
        Paragraph(
            f"Channel: {escape(archive.channel_name)} "
            f"(ID: {escape(archive.channel_id)})",
            meta_style,
        ),
        Paragraph(f"Captured at: {escape(archive.captured_at)}", meta_style),
    ]
    if archive.date_from or archive.date_to:
        story.append(
            Paragraph(
                "Selected period: "
                f"{escape(archive.date_from or 'not specified')} — "
                f"{escape(archive.date_to or 'not specified')}",
                meta_style,
            )
        )
    story.append(Paragraph(f"Messages: {len(archive.messages)}", meta_style))
    if archive.source_browser:
        story.append(Paragraph(f"Source browser: {escape(archive.source_browser)}", meta_style))
    if archive.warnings:
        story.append(Spacer(1, 4))
        story.append(Paragraph("<b>Capture warnings</b>", body_style))
        for warning in archive.warnings:
            story.append(Paragraph(f"- {escape(warning)}", meta_style))

    story.extend(
        [Spacer(1, 8), HRFlowable(width="100%", color=colors.HexColor("#DADCE0"))]
    )
    for index, message in enumerate(archive.chronological_messages(), start=1):
        if message.is_thread_reply:
            story.append(Paragraph("Thread reply", meta_style))
        story.extend(_message_flowables(message, body_style, meta_style))
        if index < len(archive.messages):
            story.extend(
                [
                    Spacer(1, 4),
                    HRFlowable(width="100%", color=colors.HexColor("#E8EAED")),
                    Spacer(1, 7),
                ]
            )

    def draw_page(canvas, document) -> None:
        canvas.saveState()
        canvas.setFont(regular_font, 7)
        canvas.setFillColor(colors.HexColor("#80868B"))
        canvas.drawString(18 * mm, 10 * mm, "Slack Evidence Exporter — local archive rendering")
        canvas.drawRightString(192 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=18 * mm,
        title="Slack Conversation Export",
        author="Slack Evidence Exporter",
    )
    document.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    return output
