from slack_evidence_exporter.domain.models import ConversationArchive, SlackMessage


def message(message_id: str, timestamp: str, thread_ts: str | None = None) -> SlackMessage:
    return SlackMessage(
        message_id=message_id,
        timestamp=timestamp,
        author_name="Example User",
        text=message_id,
        channel_id="C123",
        channel_name="evidence-test",
        thread_ts=thread_ts,
    )


def test_messages_are_sorted_chronologically_without_losing_thread_reference():
    parent = message("100.0", "2026-01-01T10:00:00+00:00")
    reply = message("102.0", "2026-01-01T10:02:00+00:00", thread_ts="100.0")
    earlier = message("101.0", "2026-01-01T10:01:00+00:00")

    archive = ConversationArchive(
        workspace_name="Example",
        channel_id="C123",
        channel_name="evidence-test",
        captured_at="2026-01-01T11:00:00+00:00",
        messages=[reply, parent, earlier],
    )

    ordered = archive.chronological_messages()
    assert [item.message_id for item in ordered] == ["100.0", "101.0", "102.0"]
    assert ordered[-1].is_thread_reply
    assert ordered[-1].thread_ts == "100.0"


def test_message_timestamp_must_include_timezone():
    try:
        message("100.0", "2026-01-01T10:00:00")
    except ValueError as exc:
        assert "timezone" in str(exc)
    else:
        raise AssertionError("Expected timezone validation to fail")


def test_duplicate_message_ids_are_rejected():
    duplicate_a = message("100.0", "2026-01-01T10:00:00+00:00")
    duplicate_b = message("100.0", "2026-01-01T10:01:00+00:00")

    try:
        ConversationArchive(
            workspace_name="Example",
            channel_id="C123",
            channel_name="evidence-test",
            captured_at="2026-01-01T11:00:00+00:00",
            messages=[duplicate_a, duplicate_b],
        )
    except ValueError as exc:
        assert "duplicate" in str(exc)
    else:
        raise AssertionError("Expected duplicate message IDs to be rejected")
