"""Typed models for normalized Slack conversation records.

The models deliberately keep message text and metadata separate from rendering.
Timestamps must be timezone-aware ISO-8601 values to avoid ambiguous exports.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


def _validate_iso_datetime(value: str, field_name: str) -> None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid ISO-8601 datetime") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field_name} must include a timezone offset")


@dataclass(slots=True)
class SlackMessage:
    """One Slack message, including its optional parent-thread reference."""

    message_id: str
    timestamp: str
    author_name: str
    text: str
    channel_id: str
    channel_name: str
    permalink: str | None = None
    thread_ts: str | None = None
    reply_count: int = 0
    attachments: list[dict[str, Any]] = field(default_factory=list)
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.message_id.strip():
            raise ValueError("message_id cannot be empty")
        if not self.author_name.strip():
            raise ValueError("author_name cannot be empty")
        _validate_iso_datetime(self.timestamp, "timestamp")
        if self.reply_count < 0:
            raise ValueError("reply_count cannot be negative")

    @property
    def is_thread_reply(self) -> bool:
        return bool(self.thread_ts and self.thread_ts != self.message_id)

    @property
    def sort_key(self) -> datetime:
        return datetime.fromisoformat(self.timestamp.replace("Z", "+00:00"))


@dataclass(slots=True)
class ConversationArchive:
    """Portable archive containing a conversation and capture provenance."""

    workspace_name: str
    channel_id: str
    channel_name: str
    captured_at: str
    messages: list[SlackMessage]
    date_from: str | None = None
    date_to: str | None = None
    source_browser: str | None = None
    source_url: str | None = None
    warnings: list[str] = field(default_factory=list)
    schema_version: int = 1

    def __post_init__(self) -> None:
        _validate_iso_datetime(self.captured_at, "captured_at")
        seen_ids: set[str] = set()
        for message in self.messages:
            if message.message_id in seen_ids:
                raise ValueError(f"duplicate message_id: {message.message_id}")
            seen_ids.add(message.message_id)

    def chronological_messages(self) -> list[SlackMessage]:
        """Return a stable chronological copy without changing original data."""
        return sorted(self.messages, key=lambda item: item.sort_key)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible primitives in chronological order."""
        data = asdict(self)
        data["messages"] = [
            asdict(message) for message in self.chronological_messages()
        ]
        return data
