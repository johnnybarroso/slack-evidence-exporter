from slack_evidence_exporter.domain.models import ConversationArchive, SlackMessage
from slack_evidence_exporter.exporters.image_exporter import export_images
from slack_evidence_exporter.exporters.pdf_exporter import export_pdf


def sample_archive():
    return ConversationArchive(
        workspace_name="Example",
        channel_id="C123",
        channel_name="evidence-test",
        captured_at="2026-01-01T11:00:00+00:00",
        messages=[
            SlackMessage(
                message_id="100.0",
                timestamp="2026-01-01T10:00:00+00:00",
                author_name="María",
                text="First message with accents: ação, evidência.",
                channel_id="C123",
                channel_name="evidence-test",
            ),
            SlackMessage(
                message_id="101.0",
                timestamp="2026-01-01T10:02:00+00:00",
                author_name="João",
                text="Thread reply",
                channel_id="C123",
                channel_name="evidence-test",
                thread_ts="100.0",
            ),
        ],
    )


def test_pdf_export_creates_file(tmp_path):
    output = export_pdf(sample_archive(), tmp_path / "conversation.pdf")
    assert output.is_file()
    assert output.read_bytes().startswith(b"%PDF")


def test_image_export_creates_paginated_png(tmp_path):
    outputs = export_images(sample_archive(), tmp_path, image_format="PNG")
    assert len(outputs) == 1
    assert outputs[0].is_file()
    assert outputs[0].read_bytes().startswith(b"\x89PNG")


def test_image_export_accepts_jpg(tmp_path):
    outputs = export_images(
        sample_archive(), tmp_path, image_format="JPG", base_name="capture"
    )
    assert len(outputs) == 1
    assert outputs[0].suffix == ".jpg"
    assert outputs[0].read_bytes().startswith(b"\xff\xd8")
