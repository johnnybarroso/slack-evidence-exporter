"""Paginated PNG/JPEG renderer for a normalized Slack conversation archive."""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from slack_evidence_exporter.domain.models import ConversationArchive, SlackMessage

PAGE_WIDTH = 1600
PAGE_HEIGHT = 2200
MARGIN = 96
CONTENT_WIDTH = PAGE_WIDTH - (2 * MARGIN)
BOTTOM_LIMIT = PAGE_HEIGHT - 120
LINE_HEIGHT = 34


def _font_paths() -> tuple[Path, Path]:
    windir = os.environ.get("WINDIR")
    if windir:
        fonts = Path(windir) / "Fonts"
        regular, bold = fonts / "segoeui.ttf", fonts / "segoeuib.ttf"
        if regular.is_file() and bold.is_file():
            return regular, bold

    regular = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    bold = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    return regular, bold


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    regular_path, bold_path = _font_paths()
    candidate = bold_path if bold else regular_path
    if candidate.is_file():
        return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    """Wrap paragraphs by measured pixel width and preserve blank lines."""
    result: list[str] = []
    for paragraph in (text or "[Empty message]").splitlines() or ["[Empty message]"]:
        if not paragraph:
            result.append("")
            continue
        words = paragraph.split(" ")
        line = ""
        for word in words:
            candidate = word if not line else f"{line} {word}"
            if font.getlength(candidate) <= max_width:
                line = candidate
                continue
            if line:
                result.append(line)
                line = ""
            if font.getlength(word) <= max_width:
                line = word
            else:
                fragment = ""
                for char in word:
                    if fragment and font.getlength(fragment + char) > max_width:
                        result.append(fragment)
                        fragment = char
                    else:
                        fragment += char
                line = fragment
        if line:
            result.append(line)
    return result or [""]


def _new_page(
    archive: ConversationArchive,
    page_number: int,
    title_font: ImageFont.ImageFont,
    meta_font: ImageFont.ImageFont,
):
    image = Image.new("RGB", (PAGE_WIDTH, PAGE_HEIGHT), "#F3F4F6")
    draw = ImageDraw.Draw(image)
    draw.text(
        (MARGIN, 42),
        "SLACK CONVERSATION EXPORT",
        font=title_font,
        fill="#202124",
    )
    channel_line = (
        f"{archive.workspace_name}  /  #{archive.channel_name}  /  "
        f"{archive.channel_id}  /  Page {page_number}"
    )
    draw.text((MARGIN, 95), channel_line, font=meta_font, fill="#5F6368")

    metadata = [f"Captured at: {archive.captured_at}"]
    if archive.date_from or archive.date_to:
        metadata.append(
            f"Selected period: {archive.date_from or 'not specified'} "
            f"to {archive.date_to or 'not specified'}"
        )
    metadata.append(f"Messages in archive: {len(archive.messages)}")
    if archive.source_browser:
        metadata.append(f"Source browser: {archive.source_browser}")
    if archive.warnings:
        metadata.append(f"Capture warnings: {len(archive.warnings)}")

    current_y = 132
    for line in metadata:
        for wrapped in _wrap_text(line, meta_font, CONTENT_WIDTH):
            draw.text((MARGIN, current_y), wrapped, font=meta_font, fill="#5F6368")
            current_y += 25

    draw.line(
        (MARGIN, current_y + 8, PAGE_WIDTH - MARGIN, current_y + 8),
        fill="#DADCE0",
        width=2,
    )
    return image, draw, current_y + 35


def _message_card(
    draw: ImageDraw.ImageDraw,
    message: SlackMessage,
    text_lines: list[str],
    y: int,
    author_font: ImageFont.ImageFont,
    meta_font: ImageFont.ImageFont,
    body_font: ImageFont.ImageFont,
    continued: bool,
    include_attachments: bool,
) -> int:
    body_height = max(LINE_HEIGHT, len(text_lines) * LINE_HEIGHT)
    attachment_height = 30 if include_attachments and message.attachments else 0
    card_height = 34 + 38 + 30 + 16 + body_height + attachment_height + 30
    x1, x2 = MARGIN, PAGE_WIDTH - MARGIN
    y2 = y + card_height

    draw.rounded_rectangle(
        (x1, y, x2, y2),
        radius=18,
        fill="#FFFFFF",
        outline="#DADCE0",
        width=2,
    )
    if message.is_thread_reply:
        draw.rounded_rectangle((x1, y, x1 + 10, y2), radius=5, fill="#9AA0A6")

    left = x1 + 34
    current_y = y + 26
    author_label = f"{message.author_name}  ·  {message.timestamp}"
    if continued:
        author_label += "  (continued)"
    draw.text((left, current_y), author_label, font=author_font, fill="#202124")
    current_y += 38

    info = f"Message ID: {message.message_id}"
    if message.is_thread_reply:
        info += f"  ·  Reply to: {message.thread_ts}"
    draw.text((left, current_y), info, font=meta_font, fill="#5F6368")
    current_y += 42

    for line in text_lines:
        draw.text((left, current_y), line, font=body_font, fill="#202124")
        current_y += LINE_HEIGHT

    if include_attachments and message.attachments:
        draw.text(
            (left, current_y + 5),
            f"Attachments recorded: {len(message.attachments)}",
            font=meta_font,
            fill="#5F6368",
        )
    return y2 + 24


def export_images(
    archive: ConversationArchive,
    destination_dir: str | Path,
    image_format: str = "PNG",
    base_name: str = "slack-conversation",
) -> list[Path]:
    """Render the entire archive to numbered PNG/JPEG pages.

    Very long individual messages are continued onto subsequent pages. Each
    continuation repeats the author, timestamp, message ID, and thread parent.
    """
    normalized_format = image_format.upper()
    if normalized_format not in {"PNG", "JPG", "JPEG"}:
        raise ValueError("image_format must be PNG, JPG, or JPEG")

    extension = "jpg" if normalized_format in {"JPG", "JPEG"} else "png"
    pil_format = "JPEG" if extension == "jpg" else "PNG"
    output_dir = Path(destination_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    title_font = _load_font(34, bold=True)
    author_font = _load_font(25, bold=True)
    meta_font = _load_font(19)
    body_font = _load_font(23)

    pages: list[Image.Image] = []
    page_number = 1
    image, draw, cursor_y = _new_page(archive, page_number, title_font, meta_font)

    for message in archive.chronological_messages():
        lines = _wrap_text(message.text, body_font, CONTENT_WIDTH - 72)
        offset = 0
        continued = False

        while offset < len(lines):
            available_height = BOTTOM_LIMIT - cursor_y
            # Reserve card padding, metadata, footer spacing, and possible
            # attachment metadata before deciding how many body lines fit.
            minimum_overhead = 202
            if available_height < minimum_overhead + LINE_HEIGHT:
                pages.append(image)
                page_number += 1
                image, draw, cursor_y = _new_page(
                    archive, page_number, title_font, meta_font
                )
                available_height = BOTTOM_LIMIT - cursor_y

            maximum_lines = max(
                1, (available_height - minimum_overhead) // LINE_HEIGHT
            )
            chunk = lines[offset : offset + maximum_lines]
            offset += len(chunk)
            is_last_chunk = offset >= len(lines)

            cursor_y = _message_card(
                draw=draw,
                message=message,
                text_lines=chunk,
                y=cursor_y,
                author_font=author_font,
                meta_font=meta_font,
                body_font=body_font,
                continued=continued,
                include_attachments=is_last_chunk,
            )
            continued = True

            if not is_last_chunk:
                pages.append(image)
                page_number += 1
                image, draw, cursor_y = _new_page(
                    archive, page_number, title_font, meta_font
                )

    pages.append(image)
    paths: list[Path] = []
    for index, page in enumerate(pages, start=1):
        page_draw = ImageDraw.Draw(page)
        page_draw.line(
            (MARGIN, PAGE_HEIGHT - 82, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 82),
            fill="#DADCE0",
            width=2,
        )
        page_draw.text(
            (MARGIN, PAGE_HEIGHT - 68),
            f"Generated by Slack Evidence Exporter  |  Captured at: {archive.captured_at}",
            font=meta_font,
            fill="#5F6368",
        )
        path = output_dir / f"{base_name}-{index:03d}.{extension}"
        if pil_format == "JPEG":
            page.save(path, format=pil_format, quality=95, optimize=True)
        else:
            page.save(path, format=pil_format, optimize=True)
        paths.append(path)
    return paths
