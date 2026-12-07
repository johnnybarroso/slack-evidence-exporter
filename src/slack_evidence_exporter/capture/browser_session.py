"""Launch a persistent, app-specific browser profile for manual Slack login.

This is a session launcher only. It does not yet extract message data.
The profile contains authentication cookies and must remain local/private.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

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


def run_browser_session(browser_name: str, should_stop: Callable[[], bool]) -> None:
    """Open Slack in a persistent profile until the user closes it or stops.

    Users sign in manually. No credentials are read by this application.
    """
    if browser_name not in SUPPORTED_BROWSERS:
        raise ValueError(f"Unsupported browser: {browser_name}")

    channel = SUPPORTED_BROWSERS[browser_name]
    profile_dir = browser_profile_root() / channel
    profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        if channel == "firefox":
            engine = playwright.firefox
            launch_options = {}
        else:
            # Chrome and Edge are branded Chromium channels in Playwright.
            engine = playwright.chromium
            launch_options = {
                "channel": channel,
                "args": ["--start-maximized"],
            }

        browser_context = engine.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=False,
            viewport={"width": 1440, "height": 900},
            **launch_options,
        )

        try:
            pages = browser_context.pages
            page = pages[0] if pages else browser_context.new_page()
            if not page.url.startswith("https://app.slack.com/"):
                page.goto(SLACK_URL, wait_until="domcontentloaded", timeout=60_000)

            while not should_stop():
                pages = browser_context.pages
                if not pages:
                    break
                pages[0].wait_for_timeout(500)
        except PlaywrightError:
            # Browser shutdown during manual use is an expected exit condition.
            pass
        finally:
            browser_context.close()
