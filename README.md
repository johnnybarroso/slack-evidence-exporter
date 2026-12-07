# Slack Evidence Exporter

Windows desktop application for capturing and organizing Slack conversation records from a user-authenticated browser session.

The application is being developed for evidence organization: it preserves message text and available metadata, keeps thread relationships where exposed by Slack's web interface, creates visual exports, and generates SHA-256 integrity manifests.

> Important: An export or hash does not, by itself, prove authenticity, completeness, or legal admissibility. Preserve source records and consider professional digital-forensics handling and qualified legal advice when preparing evidence for a proceeding.

## Current implementation

- Windows desktop interface built with PySide6.
- Browser session launcher for installed Microsoft Edge and Google Chrome, plus Playwright-managed Firefox.
- Dedicated local browser profiles; the user signs in manually.
- Capture of currently rendered messages, plus a best-effort history mode that scrolls upward and merges snapshots with duplicate detection.
- Extraction of visible author, timestamp, message ID, text, channel, permalink, links, attachments, and available reply-count metadata.
- Thread relationship retention when a thread pane is open and its message structure is exposed in the page.
- Date filtering by the Windows machine's local date, while retaining a parent message as context when an in-range reply refers to it.
- Structured JSON archive, reconstructed PDF transcript, paginated PNG/JPG transcript pages, and a direct PNG screenshot of the current browser viewport.
- SHA-256 manifest for generated capture files.
- Warnings when Slack indicates replies are missing or only currently rendered messages could be captured.
- Unit tests and a GitHub Actions workflow.

## Important capture limitations

This version does NOT yet guarantee a complete channel history or every reply in every thread.

- History traversal is a bounded best-effort UI scroll (100 scroll attempts by default), not an authoritative Slack export. Slow loading, layout changes, hidden/virtualized content, or workspace restrictions can still omit messages.
- It does not automatically open every thread. To include replies, open the thread pane before capture; history mode may capture visible replies but does not enumerate every thread in the channel.
- To include replies, open the desired thread pane in Slack before starting capture.
- Slack's DOM selectors are not a stable public API; a Slack UI change may require updating the extractor.
- The direct screenshot is only the visible browser viewport at capture time. PDF/PNG/JPG transcript pages are reconstructed layouts, not pixel-identical Slack screenshots.
- The standalone Slack desktop client is not currently a capture source.

For a complete export, the next major milestone is controlled history traversal and thread-by-thread verification, or a Slack API connector with the appropriate workspace-approved permissions.

## File outputs

For each capture, the selected output directory receives:
- SOURCE-SCREEN PNG — direct screenshot of the currently visible browser viewport.
- JSON — normalized archive, including warnings, metadata, and thread references.
- PDF — paginated A4 transcript when PDF is selected.
- PNG/JPG folders — paginated transcript images when selected.
- SHA-256 manifest — hashes and sizes of generated source/export files.

The SHA-256 manifest detects later file changes relative to the manifest. It does not establish who captured the material or whether Slack's visible content was complete.

## Requirements

- Windows 10/11
- Python 3.11 or newer
- Installed Chrome or Edge, or Playwright-managed Firefox

## Installation

In PowerShell:

    git clone https://github.com/johnnybarroso/slack-evidence-exporter.git
    cd slack-evidence-exporter
    py -3.12 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e .[dev]

    # Only required when using Playwright-managed Firefox:
    playwright install firefox

## Run

    python -m slack_evidence_exporter

Choose the browser, open Slack, sign in manually, navigate to the target conversation, open the desired thread (when needed), choose the date range and output format, then capture the messages currently rendered in that view.

## Privacy and security

- Never commit Slack tokens, cookies, browser profiles, credentials, or exported conversations.
- Browser profiles are stored locally under the Windows user LOCALAPPDATA folder in SlackEvidenceExporter/browser_profiles.
- Exports are saved only to the local folder selected by the user.
- The repository is public. Do not upload Slack data, screenshots, case details, or private workspace material here.
- Consider making this repository private if future development includes workspace-specific settings or test data.
- Confirm workspace policies and applicable law before collecting or distributing messages.

## Roadmap

1. Improve history traversal reliability with visible progress, loading detection, and duplicate detection.
2. Automatic enumeration and retrieval of every thread in a selected date range.
3. Capture completeness report with expected versus captured reply counts.
4. Additional source preservation, such as screenshots per message/thread and source metadata.
5. Validate against real Slack workspaces and refine selectors.
6. Package a Windows executable/installer after capture functionality is validated.

## Development status

Early working prototype. The UI, authenticated browser launch, currently-rendered DOM capture, best-effort bounded history scrolling, structured archive, PDF/PNG/JPG renderers, and hash manifest are implemented. Guaranteed full-history export, automatic discovery of all threads, desktop-client capture, and validation against real Slack workspaces remain outstanding. A GitHub Actions workflow now attempts to produce a portable Windows GUI build as a downloadable workflow artifact; it is not yet a signed installer or a tested release.

## License

No open-source license has been selected. Until one is added, this repository does not grant permission to reuse, modify, or redistribute the code.
