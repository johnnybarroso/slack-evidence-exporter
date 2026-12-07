"""Launch a persistent, app-specific browser profile for manual Slack login.

This is a session launcher only. It does not yet extract message data.
The profile contains authentication cookies and must remain local/private.
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

SUPPORTED_BROWSERS = {
    "Chrome": "chrome",
    "Edge": "msedge",
    "Firefox": "firefox",
}
SLACK_URL = "https://app.slack.com/client/"


def browser_profile_root() -> Path:
    """Return a per-user profile directory outside the source repository."""
    base = os.environ.get("LOCALAPPDATA")
    if base:
        root = Path(base) / "SlackEvidenceExporter" / "browser_profiles"
    else:
        root = Path.home() / ".slack-evidence-exporter" / "browser_profiles"
    root.mkdir(parents=True, exist_ok=True)
    return root


def run_browser_session(browser_name: str, should_stop) -> None:
    """Open Slack in a persistent profile until the user closes it or stops.

    Users sign in manually. No credentials are read by this application.
    """
    if browser_name not in SUPPORTED_BROWSERS:
        raise ValueError(f"Unsupported browser: {browser_name}")

    engine_name = SUPPORTED_BROWSERS[browser_name]
    profile_dir = browser_profile_root() / engine_name
    profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        engine = getattr(playwright, engine_name)
        options = {
            "user_data_dir": str(profile_dir),
            "headless": False,
            "viewport": {"width": 1440, "height": 900},
            "args": ["--start-maximized"] if engine_name in {"chromium"} else [],
        }

        # Playwright's branded Chrome/Edge channels are Chromium-based; Firefox
        # uses its Playwright-managed browser installation.
        if engine_name == "chrome":
            browser_context = engine.launch_persistent_context(
                channel="chrome", **options
            )
        elif engine_name == "msedge":
            browser_context = engine.launch_persistent_context(
                channel="msedge", **options
            )
        else:
            browser_context = engine.launch_persistent_context(**options)

        try:
            page = browser_context.pages[0] if browser_context.pages else browser_context.new_page()
            if not page.url.startswith("https://app.slack.com/"):
                page.goto(SLACK_URL, wait_until="domcontentloaded", timeout=60_000)

            while not should_stop():
                if not browser_context.pages:
                    break
                page.wait_for_timeout(500)
        except PlaywrightError:
            # Browser shutdown during manual use is an expected exit condition.
            pass
        finally:
            browser_context.close()
