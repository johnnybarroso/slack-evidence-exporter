"""Load older virtualized Slack messages by scrolling the authenticated page.

This is a best-effort browser UI workflow, not a Slack API export. It never
bypasses workspace permissions and always reports traversal limits/warnings.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from playwright.sync_api import Page

from slack_evidence_exporter.capture.dom_extractor import (
    DOM_EXTRACT_SCRIPT,
    normalize_dom_records,
)

SCROLL_UP_SCRIPT = r"""
() => {
  const message = document.querySelector('[data-qa="message_container"]');
  if (!message) return {found: false, top: 0, height: 0};
  let node = message.parentElement;
  let candidate = null;
  while (node && node !== document.body) {
    const style = getComputedStyle(node);
    const overflow = style.overflowY;
    if ((overflow === 'auto' || overflow === 'scroll') &&
        node.scrollHeight > node.clientHeight + 20) {
      candidate = node;
      break;
    }
    node = node.parentElement;
  }
  if (!candidate) {
    candidate = document.scrollingElement || document.documentElement;
  }
  const before = candidate.scrollTop;
  candidate.scrollTop = Math.max(0, before - Math.max(250, candidate.clientHeight * 0.8));
  return {
    found: true,
    top: candidate.scrollTop,
    height: candidate.scrollHeight,
    clientHeight: candidate.clientHeight,
    changed: candidate.scrollTop < before
  };
}
"""


def capture_channel_history(
    page: Page,
    *,
    channel_hint: str = "",
    date_from: str | None = None,
    date_to: str | None = None,
    source_browser: str | None = None,
    max_scrolls: int = 100,
    settle_ms: int = 700,
) -> Any:
    """Scroll toward older messages and merge each rendered DOM snapshot.

    The bounded traversal avoids an infinite loop if Slack's layout or network
    loading stalls. Completeness is never assumed: the archive includes a
    warning describing the traversal and the configured safety limit.
    """
    if max_scrolls < 1:
        raise ValueError("max_scrolls must be at least 1")

    collected: dict[str, dict[str, Any]] = {}
    snapshots = 0
    no_growth_steps = 0
    last_oldest = ""

    for step in range(max_scrolls + 1):
        snapshot = page.evaluate(DOM_EXTRACT_SCRIPT)
        snapshots += 1
        for record in snapshot.get("messages") or []:
            key = str(record.get("message_id") or record.get("timestamp") or "")
            if key:
                collected[key] = record

        timestamps = sorted(
            str(record.get("timestamp") or record.get("message_id") or "")
            for record in collected.values()
            if record.get("timestamp") or record.get("message_id")
        )
        oldest = timestamps[0] if timestamps else ""
        if oldest and oldest == last_oldest:
            no_growth_steps += 1
        else:
            no_growth_steps = 0
        last_oldest = oldest

        if step == max_scrolls:
            break

        movement = page.evaluate(SCROLL_UP_SCRIPT)
        if not movement.get("found"):
            break
        if movement.get("top", 0) <= 2 and no_growth_steps >= 2:
            break

        page.wait_for_timeout(settle_ms)

    merged_snapshot = dict(snapshot)
    merged_snapshot["messages"] = list(collected.values())
    archive = normalize_dom_records(
        merged_snapshot,
        channel_hint=channel_hint,
        date_from=date_from,
        date_to=date_to,
        source_browser=source_browser,
    )
    archive.warnings.append(
        f"History traversal attempted {snapshots} DOM snapshots and collected "
        f"{len(collected)} unique rendered message IDs. This is best-effort UI "
        "scrolling; Slack loading delays, permissions, DOM changes, or hidden "
        "history may still cause omissions."
    )
    if snapshots >= max_scrolls + 1:
        archive.warnings.append(
            f"Safety limit reached ({max_scrolls} scroll operations). "
            "The capture may not have reached the oldest message."
        )
    return archive
