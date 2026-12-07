"""Initial PySide6 window for capturing and exporting the active Slack view."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from queue import Queue
from typing import Any

from PySide6.QtCore import QDate, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from slack_evidence_exporter.capture.browser_session import run_browser_session
from slack_evidence_exporter.capture.dom_extractor import capture_visible_conversation
from slack_evidence_exporter.capture.history_traversal import capture_channel_history
from slack_evidence_exporter.capture.desktop_uia import capture_slack_desktop
from slack_evidence_exporter.exporters.image_exporter import export_images
from slack_evidence_exporter.exporters.json_exporter import export_json
from slack_evidence_exporter.exporters.pdf_exporter import export_pdf
from slack_evidence_exporter.security.integrity import write_manifest


class BrowserWorker(QThread):
    """Own the Playwright session and all page access in a dedicated thread."""

    failed = Signal(str)
    ready = Signal()
    finished_cleanly = Signal()
    capture_completed = Signal(str, int)
    capture_failed = Signal(str)

    def __init__(self, browser_name: str) -> None:
        super().__init__()
        self.browser_name = browser_name
        self.commands: Queue[dict[str, Any]] = Queue()

    def request_capture(self, command: dict[str, Any]) -> None:
        self.commands.put(command)

    def _handle_command(self, page, command: dict[str, Any]) -> None:
        capture_type = command.get("type")
        if capture_type not in {"capture_visible", "capture_history"}:
            return

        try:
            capture_function = capture_channel_history if capture_type == "capture_history" else capture_visible_conversation
            archive = capture_function(
                page,
                channel_hint=command.get("channel_hint", ""),
                date_from=command.get("date_from"),
                date_to=command.get("date_to"),
                source_browser=self.browser_name,
            )
            if not archive.messages:
                raise ValueError(
                    "No Slack message elements were detected.\n\n"
                    f"Page URL: {archive.source_url or '(not available)'}\n"
                    f"Workspace: {archive.workspace_name}\n"
                    f"Channel: {archive.channel_name}\n\n"
                    "Check that Slack is signed in and the channel/thread is open "
                    "in the browser session launched by this tool. If the page is "
                    "visible but still fails, Slack may have changed its DOM markup; "
                    "this diagnostic capture does not prove the conversation is empty."
                )

            output_dir = Path(command["output_dir"])
            output_dir.mkdir(parents=True, exist_ok=True)
            safe_channel = re.sub(
                r"[^a-zA-Z0-9_-]+",
                "-",
                archive.channel_name.strip().lower(),
            ).strip("-") or "conversation"
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            base_name = f"slack-{safe_channel}-{stamp}"

            screenshot_path = output_dir / f"{base_name}-source-screen.png"
            try:
                page.screenshot(path=str(screenshot_path), full_page=False)
                generated_files = [screenshot_path]
                archive.warnings.append(
                    "The source-screen PNG is a direct screenshot of the visible browser "
                    "viewport only. PDF/PNG/JPG transcript files are reconstructed layouts."
                )
            except Exception as exc:
                generated_files = []
                archive.warnings.append(
                    f"The direct browser viewport screenshot could not be saved: {exc}"
                )

            generated_files.append(
                export_json(archive, output_dir / f"{base_name}.json")
            )
            selected_format = command.get("format", "PDF")

            if selected_format in {"PDF", "All formats"}:
                generated_files.append(export_pdf(archive, output_dir / f"{base_name}.pdf"))

            if selected_format in {"PNG", "All formats"}:
                generated_files.extend(
                    export_images(
                        archive,
                        output_dir / f"{base_name}-png",
                        image_format="PNG",
                        base_name=base_name,
                    )
                )

            if selected_format in {"JPG", "All formats"}:
                generated_files.extend(
                    export_images(
                        archive,
                        output_dir / f"{base_name}-jpg",
                        image_format="JPG",
                        base_name=base_name,
                    )
                )

            manifest_path = write_manifest(
                generated_files,
                output_dir / f"{base_name}-manifest.json",
            )
            warning_count = len(archive.warnings)
            message = (
                f"Export complete: {len(archive.messages)} messages, "
                f"{warning_count} warning(s).\n"
                f"Files saved in: {output_dir}\n"
                f"Integrity manifest: {manifest_path.name}"
            )
            self.capture_completed.emit(message, len(archive.messages))
        except Exception as exc:
            self.capture_failed.emit(str(exc))

    def run(self) -> None:
        try:
            run_browser_session(
                self.browser_name,
                self.isInterruptionRequested,
                commands=self.commands,
                on_ready=self.ready.emit,
                command_handler=self._handle_command,
            )
        except Exception as exc:  # surfaced to the UI
            self.failed.emit(str(exc))
        finally:
            self.finished_cleanly.emit()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Slack Evidence Exporter")
        self.setMinimumSize(780, 680)
        self.worker: BrowserWorker | None = None

        central = QWidget()
        layout = QVBoxLayout(central)

        intro = QLabel(
            "Capture Slack Web messages or the native Slack Desktop window and export "
            "a structured archive with visual copies. Desktop UI Automation is best effort."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form_box = QGroupBox("Capture configuration")
        form = QFormLayout(form_box)

        self.browser = QComboBox()
        self.browser.addItems(["Edge", "Chrome", "Firefox"])
        form.addRow("Browser", self.browser)

        self.channel = QLineEdit()
        self.channel.setPlaceholderText("Optional: channel name or Slack conversation URL")
        form.addRow("Conversation label", self.channel)

        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd/MM/yyyy")
        self.date_from.setDate(QDate.currentDate().addDays(-7))
        form.addRow("From date", self.date_from)

        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd/MM/yyyy")
        self.date_to.setDate(QDate.currentDate())
        form.addRow("To date", self.date_to)

        self.capture_mode = QComboBox()
        self.capture_mode.addItems([
            "Currently rendered messages only",
            "Scroll and collect channel history (best effort)",
        ])
        form.addRow("Capture mode", self.capture_mode)

        self.output_format = QComboBox()
        self.output_format.addItems(["PDF", "PNG", "JPG", "All formats"])
        form.addRow("Visual export", self.output_format)

        layout.addWidget(form_box)

        self.desktop_capture_button = QPushButton("Capture Slack Desktop (native Windows app)")
        self.desktop_capture_button.clicked.connect(self.capture_desktop)
        layout.addWidget(self.desktop_capture_button)

        self.launch_button = QPushButton("Open Slack for manual sign-in")
        self.launch_button.clicked.connect(self.open_slack)
        layout.addWidget(self.launch_button)

        self.capture_button = QPushButton("Capture currently rendered messages")
        self.capture_button.setEnabled(False)
        self.capture_button.clicked.connect(self.capture_messages)
        layout.addWidget(self.capture_button)

        self.stop_button = QPushButton("Close browser session")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_browser)
        layout.addWidget(self.stop_button)

        self.status = QLabel("Status: browser session not started.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        privacy = QLabel(
            "Privacy: Slack sign-in cookies are stored in a dedicated local browser "
            "profile under your Windows user folder. Do not share that profile or "
            "commit it to Git. Exports are written only to the folder you select."
        )
        privacy.setWordWrap(True)
        layout.addWidget(privacy)

        limitations = QLabel(
            "History mode scrolls upward and collects message elements as Slack renders "
            "them. It is best-effort and cannot guarantee completeness; it does not "
            "automatically open every thread. Open a thread pane before capture to collect "
            "its visible replies. Native Slack Desktop capture uses Windows UI Automation "
            "and a direct screenshot; accessible text may be incomplete and is not a full history."
        )
        limitations.setWordWrap(True)
        layout.addWidget(limitations)

        layout.addStretch(1)
        self.setCentralWidget(central)

    def capture_desktop(self) -> None:
        output_dir = QFileDialog.getExistingDirectory(
            self, "Choose desktop capture folder", str(Path.home() / "Documents")
        )
        if not output_dir:
            return
        try:
            screenshot, text_file, count = capture_slack_desktop(output_dir)
            QMessageBox.information(
                self,
                "Slack Desktop capture complete",
                f"Captured native Slack window.\nAccessible text elements: {count}\n\n"
                f"Screenshot: {screenshot.name}\nUI Automation text: {text_file.name}\n\n"
                "This is a best-effort visible-window capture, not a complete channel history."
            )
            self.status.setText("Status: Slack Desktop window captured (best effort).")
        except Exception as exc:
            QMessageBox.critical(self, "Slack Desktop capture failed", str(exc))
            self.status.setText("Status: native desktop capture failed.")

    def open_slack(self) -> None:
        if self.worker and self.worker.isRunning():
            return

        if self.date_from.date() > self.date_to.date():
            QMessageBox.warning(
                self,
                "Invalid date range",
                "The start date must be earlier than or equal to the end date.",
            )
            return

        self.worker = BrowserWorker(self.browser.currentText())
        self.worker.failed.connect(self.show_browser_error)
        self.worker.ready.connect(self.browser_ready)
        self.worker.finished_cleanly.connect(self.browser_finished)
        self.worker.capture_completed.connect(self.capture_finished)
        self.worker.capture_failed.connect(self.show_capture_error)
        self.worker.start()

        self.launch_button.setEnabled(False)
        self.capture_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status.setText(
            f"Status: starting {self.browser.currentText()}. "
            "Sign in to Slack manually and navigate to the conversation."
        )

    def browser_ready(self) -> None:
        self.capture_button.setEnabled(True)
        self.status.setText(
            "Status: Slack is open. Navigate to the channel or open the thread "
            "you want to capture, then use the capture button."
        )

    def capture_messages(self) -> None:
        if not self.worker or not self.worker.isRunning():
            return
        if self.date_from.date() > self.date_to.date():
            QMessageBox.warning(
                self,
                "Invalid date range",
                "The start date must be earlier than or equal to the end date.",
            )
            return

        output_dir = QFileDialog.getExistingDirectory(
            self,
            "Choose export folder",
            str(Path.home() / "Documents"),
        )
        if not output_dir:
            return

        self.worker.request_capture(
            {
                "type": (
                    "capture_history"
                    if self.capture_mode.currentIndex() == 1
                    else "capture_visible"
                ),
                "channel_hint": self.channel.text().strip(),
                "date_from": self.date_from.date().toString("yyyy-MM-dd"),
                "date_to": self.date_to.date().toString("yyyy-MM-dd"),
                "format": self.output_format.currentText(),
                "output_dir": output_dir,
            }
        )
        self.capture_button.setEnabled(False)
        mode_text = "scrolling through channel history" if self.capture_mode.currentIndex() == 1 else "capturing rendered messages"
        self.status.setText(f"Status: {mode_text} and generating files…")

    def capture_finished(self, message: str, message_count: int) -> None:
        self.capture_button.setEnabled(bool(self.worker and self.worker.isRunning()))
        self.status.setText(f"Status: {message_count} messages exported.")
        QMessageBox.information(self, "Export complete", message)

    def show_capture_error(self, message: str) -> None:
        self.capture_button.setEnabled(bool(self.worker and self.worker.isRunning()))
        self.status.setText("Status: capture failed.")
        QMessageBox.critical(self, "Capture failed", message)

    def stop_browser(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.status.setText("Status: closing browser session…")
            self.capture_button.setEnabled(False)
            self.stop_button.setEnabled(False)

    def browser_finished(self) -> None:
        self.launch_button.setEnabled(True)
        self.capture_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        self.status.setText("Status: browser session closed.")

    def show_browser_error(self, message: str) -> None:
        self.status.setText("Status: browser could not be started.")
        QMessageBox.critical(
            self,
            "Browser startup error",
            f"Could not start the selected browser.\n\n{message}\n\n"
            "Install Playwright browser binaries with: playwright install",
        )

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API name
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.worker.wait(10_000)
        event.accept()
