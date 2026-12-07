"""Best-effort evidence capture from the installed Slack Windows desktop client.

Uses Windows UI Automation (UIA), not browser DOM. Text availability depends on
what the Slack/Electron accessibility tree exposes. Always creates a window
screenshot and a UTF-8 dump of accessible text; does not claim full history.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from pywinauto import Desktop


def capture_slack_desktop(output_dir: str) -> tuple[Path, Path, int]:
    desktop = Desktop(backend="uia")
    candidates = desktop.windows(title_re=r"(?i).*slack.*")
    window = next((w for w in candidates if w.is_visible()), None)
    if window is None:
        raise RuntimeError(
            "Slack Desktop window not found. Open the native Slack app and "
            "the channel/conversation you want to document, then retry."
        )

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    screenshot = output / f"slack-desktop-{stamp}-window.png"
    text_file = output / f"slack-desktop-{stamp}-uia-text.txt"

    window.set_focus()
    window.capture_as_image().save(screenshot)

    lines = [
        "Slack Evidence Exporter — Windows UI Automation capture",
        f"Captured UTC: {datetime.now(timezone.utc).isoformat()}",
        f"Window title: {window.window_text()}",
        "Scope: accessible text exposed by the currently open Slack Desktop window.",
        "Warning: this is not a complete message/history export; hidden, virtualized,",
        "or inaccessible content may be omitted. The PNG is a direct window screenshot.",
        "",
        "--- UI Automation text elements ---",
    ]
    count = 0
    try:
        for control in window.descendants():
            try:
                value = (control.window_text() or "").strip()
                if value:
                    lines.append(f"[{control.element_info.control_type}] {value}")
                    count += 1
            except Exception:
                continue
    except Exception as exc:
        lines.append(f"UIA traversal error: {exc}")

    text_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return screenshot, text_file, count
