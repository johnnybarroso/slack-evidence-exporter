"""Read message records rendered in the authenticated Slack web client.

This adapter reads the browser DOM only. It does not call Slack's undocumented
internal endpoints or attempt to bypass workspace permissions. Slack's DOM is
not a stable public API, so captures carry explicit completeness warnings.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from playwright.sync_api import Page

from slack_evidence_exporter.domain.models import ConversationArchive, SlackMessage


DOM_EXTRACT_SCRIPT = r"""
() => {
  const threadPanel =
    document.querySelector('.p-threads_flexpane') ||
    document.querySelector('[data-qa="threads_flexpane"]');
  // Slack DOM markup varies between desktop web builds and virtualized views.
  // Gather message candidates from multiple known selectors and deduplicate nested wrappers.
  const candidateSelectors = [
    '[data-qa="message_container"]',
    '[data-qa="virtual-list-item"] [data-qa="message_container"]',
    '.c-message_kit__message',
    '[data-qa="message"]'
  ];
  const seenContainers = new Set();
  const containers = candidateSelectors.flatMap((selector) =>
    Array.from(document.querySelectorAll(selector))
  ).filter((el) => {
    if (seenContainers.has(el)) return false;
    seenContainers.add(el);
    return !!(
      el.querySelector('[data-qa="message_sender_name"], [data-qa="message_sender"]') ||
      el.querySelector('[data-qa="message-text"], [data-qa="message_content"]') ||
      el.querySelector('a.c-timestamp[data-ts]')
    );
  });
  const pathParts = window.location.pathname.split('/').filter(Boolean);
  const channelId =
    pathParts.find((part) => /^[CDG][A-Z0-9]{8,}$/.test(part)) || '';
  const workspaceId =
    pathParts.find((part) => /^T[A-Z0-9]{8,}$/.test(part)) || '';

  let channelName = '';
  const threadLabel = threadPanel?.closest('[aria-label^="Thread in"]')
    ?.getAttribute('aria-label') || '';
  const threadMatch = threadLabel.match(/Thread in (?:channel )?(.+)/);
  if (threadMatch) channelName = threadMatch[1].trim();
  if (!channelName) {
    const channelHeading = document.querySelector(
      '[data-qa="channel_name"], [data-qa="channel-header-name"]'
    );
    channelName = channelHeading?.innerText?.trim() || '';
  }

  const workspaceHeading = document.querySelector(
    '[data-qa="workspace_name"], [data-qa="team_name"]'
  );
  const workspaceName = workspaceHeading?.innerText?.trim() || workspaceId;

  let currentThreadRoot = null;
  const messages = [];

  for (const el of containers) {
    const senderButton = el.querySelector('[data-qa="message_sender_name"]') ||
      el.querySelector('[data-qa="message_sender"]') ||
      el.querySelector('.c-message__sender_button, .c-message__sender');
    const senderNode = senderButton;
    const sender = senderNode?.innerText?.trim() || '';

    const timestampLink = el.querySelector('a.c-timestamp[data-ts]') ||
      el.querySelector('a.c-timestamp');
    let ts = timestampLink?.getAttribute('data-ts') ||
      el.querySelector('[data-ts]')?.getAttribute('data-ts') || '';
    const permalink = timestampLink?.href || '';
    if (!ts && permalink) {
      const match = permalink.match(/\/p(\d{10})(\d{6})(?:[/?#]|$)/);
      if (match) ts = match[1] + "." + match[2];
    }

    const textNode = el.querySelector('[data-qa="message-text"]') ||
      el.querySelector('[data-qa="message_content"]') ||
      el.querySelector('.c-message__body, .c-message_kit__text') ||
      el.querySelector('[class*="message__content"]');
    const text = textNode?.innerText ?? '';

    const isRoot = el.classList.contains('c-message_kit__thread_message--root');
    if (isRoot && ts) currentThreadRoot = ts;
    const isInThreadPanel = !!threadPanel && threadPanel.contains(el);
    let threadTs = null;
    if (isInThreadPanel && currentThreadRoot) {
      threadTs = currentThreadRoot;
    } else if (isRoot && ts) {
      threadTs = ts;
    }

    let replyCount = 0;
    const actionTexts = Array.from(el.querySelectorAll('button, [role="button"], a'))
      .map((node) => (
        (node.getAttribute('aria-label') || '') + ' ' + (node.innerText || '')
      ));
    for (const label of actionTexts) {
      const match = label.match(/(\d+)\s+repl(?:y|ies)/i);
      if (match) replyCount = Math.max(replyCount, Number(match[1]));
    }

    const attachments = Array.from(
      el.querySelectorAll('[data-qa="attachment"], .c-message_attachment, [data-qa="file_attachment"]')
    ).map((node) => ({
      text: node.innerText?.trim() || '',
      links: Array.from(node.querySelectorAll('a[href]')).map((link) => ({
        text: link.innerText?.trim() || '',
        url: link.href,
      })),
    }));

    const links = Array.from(el.querySelectorAll('a[href]')).map((link) => ({
      text: link.innerText?.trim() || '',
      url: link.href,
    }));

    messages.push({
      message_id: ts,
      timestamp: ts,
      author_name: sender,
      author_id: senderButton?.getAttribute('data-message-sender') || '',
      text,
      channel_id: channelId,
      channel_name: channelName,
      permalink,
      thread_ts: threadTs,
      is_root: isRoot,
      reply_count: replyCount,
      attachments,
      links,
      class_name: el.className?.toString() || '',
      in_thread_panel: isInThreadPanel,
    });
  }

  return {
    page_title: document.title,
    page_text_hint: (document.body?.innerText || '').slice(0, 1200),
    candidate_count: containers.length,
    url: window.location.href,
    workspace_name: workspaceName || 'Unknown workspace',
    channel_id: channelId,
    channel_name: channelName,
    thread_panel_open: !!threadPanel,
    messages,
  };
}
"""


def _timestamp_to_iso(value: str) -> str:
    """Convert Slack's decimal Unix timestamp to exact UTC ISO-8601."""
    try:
        numeric = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid Slack timestamp: {value!r}") from exc

    seconds = int(numeric)
    microseconds = int((numeric - Decimal(seconds)) * Decimal(1_000_000))
    parsed = datetime.fromtimestamp(seconds, tz=timezone.utc).replace(
        microsecond=microseconds
    )
    return parsed.isoformat(timespec="microseconds").replace("+00:00", "Z")


def _within_range(timestamp: str, date_from: date | None, date_to: date | None) -> bool:
    local_day = datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone().date()
    if date_from and local_day < date_from:
        return False
    if date_to and local_day > date_to:
        return False
    return True


def normalize_dom_records(
    dom_data: dict[str, Any],
    *,
    channel_hint: str = "",
    date_from: str | None = None,
    date_to: str | None = None,
    source_browser: str | None = None,
) -> ConversationArchive:
    """Convert raw DOM records into a validated, date-filtered archive."""
    start_date = date.fromisoformat(date_from) if date_from else None
    end_date = date.fromisoformat(date_to) if date_to else None
    if start_date and end_date and start_date > end_date:
        raise ValueError("date_from must be earlier than or equal to date_to")

    warnings = [
        "Only message elements currently rendered in Slack were captured. "
        "Older or virtualized messages may be missing; this is not a full-history guarantee."
    ]
    raw_records = dom_data.get("messages") or []
    parsed: dict[str, SlackMessage] = {}

    for record in raw_records:
        raw_ts = str(record.get("timestamp") or record.get("message_id") or "")
        try:
            timestamp = _timestamp_to_iso(raw_ts)
        except (ValueError, TypeError, OverflowError, OSError):
            warnings.append(
                f"A rendered message was skipped because its timestamp could not be read: {raw_ts!r}."
            )
            continue

        message_id = str(record.get("message_id") or raw_ts)
        if not message_id:
            warnings.append("A rendered message was skipped because it had no message ID.")
            continue

        author_name = str(record.get("author_name") or "").strip()
        if not author_name:
            author_name = "(author not exposed in Slack view)"
            warnings.append(f"Author name was not exposed for message {message_id}.")

        try:
            reply_count = max(0, int(record.get("reply_count") or 0))
        except (ValueError, TypeError):
            reply_count = 0
        thread_ts = record.get("thread_ts")
        if not thread_ts and (record.get("is_root") or reply_count > 0):
            thread_ts = message_id

        message = SlackMessage(
            message_id=message_id,
            timestamp=timestamp,
            author_name=author_name,
            text=str(record.get("text") or ""),
            channel_id=str(record.get("channel_id") or dom_data.get("channel_id") or "unknown"),
            channel_name=str(
                record.get("channel_name") or dom_data.get("channel_name") or "unknown"
            ),
            author_id=record.get("author_id") or None,
            permalink=record.get("permalink") or None,
            thread_ts=str(thread_ts) if thread_ts else None,
            reply_count=reply_count,
            attachments=list(record.get("attachments") or []),
            raw_metadata={
                "class_name": record.get("class_name", ""),
                "links": list(record.get("links") or []),
                "in_thread_panel": bool(record.get("in_thread_panel")),
                "is_root": bool(record.get("is_root")),
            },
        )

        existing = parsed.get(message_id)
        if existing is None:
            parsed[message_id] = message
        elif message.is_thread_reply and not existing.is_thread_reply:
            parsed[message_id] = message
        elif message.reply_count > existing.reply_count:
            existing.reply_count = message.reply_count

    messages = list(parsed.values())
    selected = [
        message for message in messages
        if _within_range(message.timestamp, start_date, end_date)
    ]

    # Retain an out-of-range thread parent when a reply within the range needs it.
    selected_ids = {message.message_id for message in selected}
    needed_parent_ids = {
        message.thread_ts for message in selected if message.is_thread_reply
    }
    for message in messages:
        if message.message_id in needed_parent_ids and message.message_id not in selected_ids:
            selected.append(message)
            selected_ids.add(message.message_id)
            warnings.append(
                f"Parent message {message.message_id} was retained as thread context "
                "although it falls outside the selected date range."
            )

    selected.sort(key=lambda item: item.sort_key)
    thread_panel_open = bool(dom_data.get("thread_panel_open"))
    thread_roots = [message for message in messages if message.reply_count > 0]
    if thread_roots and not thread_panel_open:
        warnings.append(
            f"{len(thread_roots)} message(s) indicate a thread, but no thread panel "
            "was open. Their replies are not included in this capture."
        )
    elif thread_panel_open:
        for root in thread_roots:
            actual_replies = sum(
                1 for message in messages
                if message.thread_ts == root.message_id and message.is_thread_reply
            )
            if actual_replies < root.reply_count:
                warnings.append(
                    f"Thread {root.message_id}: Slack indicates {root.reply_count} replies, "
                    f"but only {actual_replies} were present in the rendered panel."
                )

    channel_name = channel_hint.strip() if channel_hint and "://" not in channel_hint else ""
    channel_name = channel_name or str(dom_data.get("channel_name") or "unknown")
    return ConversationArchive(
        workspace_name=str(dom_data.get("workspace_name") or "Unknown workspace"),
        channel_id=str(dom_data.get("channel_id") or "unknown"),
        channel_name=channel_name,
        captured_at=datetime.now(timezone.utc).isoformat(),
        messages=selected,
        date_from=date_from,
        date_to=date_to,
        source_browser=source_browser,
        source_url=dom_data.get("url") or None,
        warnings=warnings,
    )


def capture_visible_conversation(
    page: Page,
    *,
    channel_hint: str = "",
    date_from: str | None = None,
    date_to: str | None = None,
    source_browser: str | None = None,
) -> ConversationArchive:
    """Capture message elements currently rendered in the active Slack page."""
    dom_data = page.evaluate(DOM_EXTRACT_SCRIPT)
    return normalize_dom_records(
        dom_data,
        channel_hint=channel_hint,
        date_from=date_from,
        date_to=date_to,
        source_browser=source_browser,
    )
