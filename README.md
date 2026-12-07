# Slack Evidence Exporter

A Windows desktop application to capture Slack conversations in chronological order, including threaded replies, and export them as PDF and image files.

> **Important:** This tool helps organize and preserve conversation records. An export is not, by itself, proof of authenticity or legal admissibility. Preserve original Slack records and consult qualified counsel about evidence-handling requirements.

## Planned capabilities

- Use a user-controlled, already-authenticated browser session.
- Support Slack in Microsoft Edge, Google Chrome, and Firefox; evaluate the Slack desktop client as a separate capture source.
- Select a conversation or channel and a date range, or request all available history.
- Include replies from message threads and retain their relationship to the parent message.
- Sort messages chronologically while preserving thread context.
- Export to PDF, PNG, and JPG.
- Save a structured JSON archive and a SHA-256 manifest.
- Keep authentication data and workspace content local; never upload Slack content to this repository.

## Initial technical direction

- Python 3.12+
- PySide6 for the Windows desktop interface
- Playwright for browser automation
- Pillow and ReportLab for image/PDF output

The project is at its initial setup stage. The feature list describes the intended scope, not a guarantee that every Slack layout or workspace configuration is supported.

## Evidence integrity principles

1. Do not edit, rewrite, or silently omit captured message text.
2. Preserve timestamps, authors, channel identifiers, message links, and thread relationships wherever available.
3. Record capture time, selected date range, source workspace/channel, and export settings.
4. Generate SHA-256 hashes for exported artifacts and the source archive.
5. Clearly identify missing, inaccessible, or partially loaded messages.
6. Keep the original structured export alongside PDF/image renderings.

## Privacy and security

- Never commit Slack tokens, cookies, browser profiles, credentials, or exported conversations.
- Keep exports on the user's device by default.
- Confirm workspace policies and applicable law before collecting or distributing messages.
- Consider keeping this repository private if the project becomes workspace-specific.

## Development

Create a virtual environment and install dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .[dev]
playwright install chromium
```

Run the application:

```powershell
python -m slack_evidence_exporter
```

## Development status

**Initial setup.** The repository contains project documentation and the starter application structure. Slack extraction, robust thread reconstruction, and browser-specific compatibility still require implementation and testing against real workspaces.

## License

No license has been selected. Until one is added, reuse and redistribution are not granted by this repository.
