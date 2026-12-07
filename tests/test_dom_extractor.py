from slack_evidence_exporter.capture.dom_extractor import normalize_dom_records


def test_normalize_dom_records_preserves_thread_relationship():
    parent_ts = "1767261600.000001"
    reply_ts = "1767261660.000002"
    dom_data = {
        "url": "https://app.slack.com/client/T12345678/C12345678",
        "workspace_name": "Example workspace",
        "channel_id": "C12345678",
        "channel_name": "legal-evidence",
        "thread_panel_open": True,
        "messages": [
            {
                "message_id": parent_ts,
                "timestamp": parent_ts,
                "author_name": "Maria",
                "text": "Parent",
                "is_root": True,
                "reply_count": 1,
                "channel_id": "C12345678",
            },
            {
                "message_id": reply_ts,
                "timestamp": reply_ts,
                "author_name": "João",
                "text": "Reply",
                "thread_ts": parent_ts,
                "channel_id": "C12345678",
                "in_thread_panel": True,
            },
        ],
    }

    archive = normalize_dom_records(dom_data, source_browser="Edge")
    ordered = archive.chronological_messages()
    assert [item.message_id for item in ordered] == [parent_ts, reply_ts]
    assert ordered[1].thread_ts == parent_ts
    assert ordered[1].is_thread_reply
    assert archive.source_browser == "Edge"


def test_out_of_range_parent_is_kept_as_thread_context():
    parent_ts = "1767268800.000000"
    reply_ts = "1767355200.000000"
    dom_data = {
        "workspace_name": "Example",
        "channel_id": "C12345678",
        "channel_name": "general",
        "thread_panel_open": True,
        "messages": [
            {
                "message_id": parent_ts,
                "timestamp": parent_ts,
                "author_name": "Maria",
                "text": "Parent outside period",
                "is_root": True,
            },
            {
                "message_id": reply_ts,
                "timestamp": reply_ts,
                "author_name": "João",
                "text": "Reply inside period",
                "thread_ts": parent_ts,
            },
        ],
    }
    archive = normalize_dom_records(dom_data, date_from="2026-01-02", date_to="2026-01-02")

    assert {message.message_id for message in archive.messages} == {parent_ts, reply_ts}
    assert any("retained as thread context" in warning for warning in archive.warnings)


def test_normalizer_warns_that_visible_dom_is_not_full_history():
    archive = normalize_dom_records(
        {
            "workspace_name": "Example",
            "channel_id": "C12345678",
            "channel_name": "general",
            "messages": [],
        }
    )
    assert any("not a full-history guarantee" in warning for warning in archive.warnings)
