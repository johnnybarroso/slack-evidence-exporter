"""Initial PySide6 window for configuring a Slack capture session."""

from __future__ import annotations

from PySide6.QtCore import QDate, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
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


class BrowserWorker(QThread):
    """Keep Playwright's synchronous session off the Qt UI thread."""

    failed = Signal(str)
    finished_cleanly = Signal()

    def __init__(self, browser_name: str) -> None:
        super().__init__()
        self.browser_name = browser_name

    def run(self) -> None:
        try:
            run_browser_session(self.browser_name, self.isInterruptionRequested)
        except Exception as exc:  # surfaced to the user instead of crashing Qt
            self.failed.emit(str(exc))
        finally:
            self.finished_cleanly.emit()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Slack Evidence Exporter")
        self.setMinimumSize(760, 560)
        self.worker: BrowserWorker | None = None

        central = QWidget()
        layout = QVBoxLayout(central)

        intro = QLabel(
            "Organize Slack conversation captures with chronological ordering, "
            "thread context, and file-integrity records."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form_box = QGroupBox("Capture filters — configuration preview")
        form = QFormLayout(form_box)

        self.browser = QComboBox()
        self.browser.addItems(["Edge", "Chrome", "Firefox"])
        form.addRow("Browser", self.browser)

        self.channel = QLineEdit()
        self.channel.setPlaceholderText("Optional: channel name or Slack conversation URL")
        form.addRow("Conversation", self.channel)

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

        layout.addWidget(form_box)

        self.launch_button = QPushButton("Open Slack for manual sign-in")
        self.launch_button.clicked.connect(self.open_slack)
        layout.addWidget(self.launch_button)

        self.stop_button = QPushButton("Close browser session")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_browser)
        layout.addWidget(self.stop_button)

        self.status = QLabel("Status: browser session not started.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        privacy = QLabel(
            "Privacy: the app uses a dedicated local browser profile. It stores "
            "Slack sign-in cookies on this computer. Do not share that profile "
            "or commit it to Git. This initial version opens Slack but does not "
            "yet extract messages or export PDF/images."
        )
        privacy.setWordWrap(True)
        layout.addWidget(privacy)

        roadmap = QLabel(
            "Next implementation steps: conversation discovery, message history "
            "capture, complete thread retrieval, chronological normalization, "
            "then PDF/PNG/JPG rendering and SHA-256 manifests."
        )
        roadmap.setWordWrap(True)
        layout.addWidget(roadmap)

        layout.addStretch(1)
        self.setCentralWidget(central)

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
        self.worker.finished_cleanly.connect(self.browser_finished)
        self.worker.start()

        self.launch_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status.setText(
            f"Status: starting {self.browser.currentText()}. "
            "Sign in to Slack manually in the opened browser."
        )

    def stop_browser(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.status.setText("Status: closing browser session…")
            self.stop_button.setEnabled(False)

    def browser_finished(self) -> None:
        self.launch_button.setEnabled(True)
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
            self.worker.wait(5_000)
        event.accept()
