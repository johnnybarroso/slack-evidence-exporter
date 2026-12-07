from __future__ import annotations

from slack_evidence_exporter.capture.history_traversal import (
    DOM_EXTRACT_SCRIPT,
    SCROLL_UP_SCRIPT,
    capture_channel_history,
)


class FakePage:
    def __init__(self) -> None:
        self.snapshots = [
            {
                "url": "https://app.slack.com/client/T12345678/C12345678",
                "workspace_name": "Test",
                "channel_id": "C12345678",
                "channel_name": "general",
                "thread_panel_open": False,
                "messages": [
                    {"message_id": "1710000000.000001", "timestamp": "1710000000.000001",
                     "author_name": "Alice", "text": "newer", "reply_count": 0}
                ],
            },
            {
                "url": "https://app.slack.com/client/T12345678/C12345678",
                "workspace_name": "Test",
                "channel_id": "C12345678",
                "channel_name": "general",
                "thread_panel_open": False,
                "messages": [
                    {"message_id": "1709990000.000001", "timestamp": "1709990000.000001",
                     "author_name": "Bob", "text": "older", "reply_count": 0},
                    {"message_id": "1710000000.000001", "timestamp": "1710000000.000001",
                     "author_name": "Alice", "text": "newer", "reply_count": 0},
                ],
            },
        ]
        self.index = 0
        self.scrolls = 0

    def evaluate(self, script: str):
        if script == DOM_EXTRACT_SCRIPT:
            result = self.snapshots[min(self.index, len(self.snapshots) - 1)]
            self.index += 1
            return result
        if script == SCROLL_UP_SCRIPT:
            self.scrolls += 1
            return {"found": True, "top": 0, "height": 2000, "clientHeight": 900, "changed": True}
        raise AssertionError("Unexpected script")

    def wait_for_timeout(self, _milliseconds: int) -> None:
        pass


def test_history_capture_merges_snapshots_and_deduplicates_messages() -> None:
    page = FakePage()
    archive = capture_channel_history(page, max_scrolls=3, settle_ms=0)

    assert len(archive.messages) == 2
    assert {message.text for message in archive.messages} == {"older", "newer"}
    assert page.scrolls >= 1
    assert any("History traversal attempted" in warning for warning in archive.warnings)


def test_history_capture_rejects_zero_scroll_limit() -> None:
    page = FakePage()
    try:
        capture_channel_history(page, max_scrolls=0)
    except ValueError as error:
        assert "at least 1" in str(error)
    else:
        raise AssertionError("Expected invalid max_scrolls to be rejected")
