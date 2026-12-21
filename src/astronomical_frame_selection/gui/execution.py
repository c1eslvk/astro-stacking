"""Run shared operations on a single background thread."""

import traceback
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..domain import RecordingId, Registry
from ..storage.registry import resolve_scope
from ..workflow import Progress, validate


def label(identity: RecordingId) -> str:
    return f"{identity.object_id} / {identity.session_id} / {identity.recording_id}"


class Operation(QThread):
    progress = Signal(object)
    inspected = Signal(str)

    def __init__(
        self,
        registry: Registry,
        recording: RecordingId | tuple[RecordingId, ...] | None,
        output: Path | None,
        profile: str,
    ) -> None:
        super().__init__()
        self.path = registry.path
        self.digest = registry.sha256
        self.recording = recording
        self.output = output
        self.profile = profile
        self.cancel = Event()
        self.status = "failed"
        self.details = ""
        self.directory: Path | None = None

    def run(self) -> None:
        try:
            if self.output is None:
                self.inspect()
            else:
                from ..runs import read_run, run_profile

                self.directory = run_profile(
                    self.path,
                    self.recording,
                    self.output,
                    self.progress.emit,
                    self.cancel,
                    expected_sha256=self.digest,
                    profile=self.profile,
                )
                saved = read_run(self.directory)
                self.status = saved["status"]
                diagnostics = saved["diagnostics"]
                self.details = (
                    f"{self.directory}\n{saved['elapsed_seconds']:.2f} s"
                    f"   ·   Findings {diagnostics['findings']}"
                    f"   ·   Warnings {diagnostics['warnings']}"
                    f"   ·   Unavailable measurements {diagnostics['unavailable_measurements']}"
                    f"   ·   Excluded purposes {diagnostics['excluded_purposes']}"
                )
                if self.profile in ("planetary", "contrast", "lunar"):
                    self.details += (
                        f"\nVerified scores {diagnostics['verified_scores']} · Changes {diagnostics['verified_changes']}"
                        f" · Verification failures {diagnostics['verification_failures']}"
                    )
                    if (
                        self.status == "complete"
                        and diagnostics["verification_failures"]
                    ):
                        self.status = "completed with verification failures"
                    elif (
                        self.status == "complete" and not diagnostics["verified_scores"]
                    ):
                        self.status = (
                            f"completed without available {self.profile} measurements"
                        )
                    for reason in dict.fromkeys(
                        row["explanation"]
                        for row in saved["tables"]["measurements"]
                        if row["reason"]
                    ):
                        self.details += f"\n{reason}"
                if saved["stopped_at"]:
                    self.details += f"\nStopped at {saved['stopped_at']}"
        except Exception:
            self.status = "failed"
            self.details = traceback.format_exc()

    def inspect(self) -> None:
        count = findings = warnings = 0
        for record, check in validate(
            self.path,
            self.recording,
            self.cancel,
            self.progress.emit,
            expected_sha256=self.digest,
        ):
            count += 1
            findings += len(check.findings)
            warnings += len(check.warnings)
            lines = [
                f"{label(record.id)}   [{record.role}]   Headers {len(check.headers)}/{len(record.stacks)}   ROI verified {check.verified}"
            ]
            for warning in check.warnings:
                lines.append(f"  Warning {warning.code} — {warning.explanation}")
            for finding in check.findings:
                lines.append(f"  {finding.reason.code} — {finding.reason.explanation}")
            self.inspected.emit("\n".join(lines))
        self.status = "cancelled" if self.cancel.is_set() else "complete"
        self.details = f"Inspected {count} recordings   ·   Findings {findings}   ·   Warnings {warnings}   ·   No files written"


class RunPanel(QWidget):
    busy = Signal(bool)
    open_run = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.job: Operation | None = None
        self.registry: Registry | None = None
        self.recording: RecordingId | None = None
        self.directory: Path | None = None
        layout = QVBoxLayout(self)
        self.source = QLabel()
        self.source.setTextFormat(Qt.TextFormat.PlainText)
        self.source.setWordWrap(True)
        layout.addWidget(self.source)
        self.controls = QWidget()
        form = QVBoxLayout(self.controls)
        form.setContentsMargins(0, 0, 0, 0)
        self.scope = QComboBox()
        self.scope.addItems(
            [
                "Current recording",
                "All recordings",
                "Current session and role",
                "Current object and role",
            ]
        )
        form.addWidget(self.scope)
        self.profile = QComboBox()
        self.profile.addItem("Diagnostic · red-channel means", "diagnostic")
        self.profile.addItem(
            "Planetary · verified sharpness and noise (D74)", "planetary"
        )
        self.profile.addItem("Contrast · local RMS (H2)", "contrast")
        self.profile.addItem("Lunar · sharpness, noise and contrast", "lunar")
        form.addWidget(self.profile)
        self.description = QLabel()
        self.description.setWordWrap(True)
        form.addWidget(self.description)
        row = QHBoxLayout()
        self.root = QLineEdit(str(Path("results").absolute()))
        browse = QPushButton("Choose output folder…")
        browse.clicked.connect(self.choose)
        row.addWidget(self.root)
        row.addWidget(browse)
        form.addLayout(row)
        layout.addWidget(self.controls)
        note = QLabel(
            "Validate checks TIFF headers, SHA-256, duplicate inputs, geometry and saved ROI reviews without decoding images. Choose All recordings to check for reuse across recordings."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        actions = QHBoxLayout()
        self.validate_button = QPushButton("Validate")
        self.analyze_button = QPushButton("Analyze and save")
        self.stop = QPushButton("Cancel")
        self.view = QPushButton("View saved run")
        for button in (self.validate_button, self.analyze_button, self.stop, self.view):
            actions.addWidget(button)
        self.validate_button.clicked.connect(lambda: self.start(False))
        self.analyze_button.clicked.connect(lambda: self.start(True))
        self.stop.clicked.connect(self.request_cancel)
        self.view.clicked.connect(lambda: self.open_run.emit(self.directory))
        self.stop.setEnabled(False)
        self.view.setEnabled(False)
        layout.addLayout(actions)
        self.status = QLabel("Idle")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setValue(0)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.status)
        layout.addWidget(self.bar)
        layout.addWidget(self.log, 1)
        self.scope.currentIndexChanged.connect(self.reset_context)
        self.profile.currentIndexChanged.connect(self.reset_context)
        self.root.textChanged.connect(self.reset_context)
        self.set_source(None, None, False)

    def choose(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Analysis output folder", self.root.text()
        )
        if folder:
            self.root.setText(folder)

    def set_source(
        self, registry: Registry | None, recording: RecordingId | None, dirty: bool
    ) -> None:
        changed = registry is not self.registry or recording != self.recording or dirty
        self.registry = registry
        self.recording = recording
        self.dirty = dirty
        text = "Open a registry in Stack review."
        if registry and recording:
            text = f"{registry.path}\nCurrent recording   ·   {label(recording)}"
        elif registry:
            text = f"{registry.path}\nNo recording selected. Choose a recording or use All recordings."
        if dirty:
            text += "\nSave or discard ROI changes before starting."
        self.source.setText(text)
        if changed:
            self.reset_context()
        else:
            self.enable_actions()

    @property
    def ready(self) -> bool:
        return (
            self.registry is not None
            and not self.dirty
            and (self.scope.currentIndex() == 1 or self.recording is not None)
        )

    @Slot()
    def reset_context(self) -> None:
        self.description.setText(
            "Main recordings only. Verify one detail ROI (Jupiter 14 × 16, Saturn 10 × 12) and a separate 8 × 8 on-object noise ROI. Width × height in pixels. Includes signed changes and Pareto."
            if self.profile.currentData() == "planetary"
            else "Moon: 32 × 32 detail, 16 × 16 smooth on-object noise, optional 16 × 16 lunar control. Leave 4 px around detail. Review terrain and shadows. No recommendations."
            if self.profile.currentData() == "lunar"
            else "One verified detail ROI in pixels: Jupiter 14 × 16, Saturn 10 × 12, Moon 32 × 32. Median RMS contrast at 5 px, sensitivity at 3 and 7 px. Check shadows and clipping."
            if self.profile.currentData() == "contrast"
            else "Analyze saves the mean red value for each stack and verified detail region."
        )
        if self.job is not None:
            return
        self.directory = None
        self.view.setEnabled(False)
        self.status.setText("Idle")
        self.log.clear()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.enable_actions()

    def enable_actions(self) -> None:
        self.controls.setEnabled(self.job is None)
        self.validate_button.setEnabled(self.ready and self.job is None)
        self.analyze_button.setEnabled(self.ready and self.job is None)

    def start(self, analyze: bool) -> None:
        if not self.ready or self.job is not None:
            return
        if analyze and not self.root.text().strip():
            self.status.setText("Choose an output folder.")
            return
        scope = self.scope.currentIndex()
        recording = self.recording if scope == 0 else None
        description = label(recording) if recording else "All recordings"
        if scope in (2, 3):
            (current,) = resolve_scope(self.registry, recording=self.recording)
            recording = tuple(
                r.id
                for r in resolve_scope(self.registry, all_recordings=True)
                if r.id.object_id == current.id.object_id
                and r.role == current.role
                and (scope == 3 or r.id.session_id == current.id.session_id)
            )
            description = f"{self.scope.currentText()} · {current.role.value} · {len(recording)} recordings"
        output = Path(self.root.text()) if analyze else None
        self.directory = None
        self.view.setEnabled(False)
        job = Operation(self.registry, recording, output, self.profile.currentData())
        self.job = job
        job.progress.connect(self.report)
        job.inspected.connect(self.log.appendPlainText)
        job.finished.connect(self.finished)
        self.enable_actions()
        self.stop.setEnabled(True)
        self.busy.emit(True)
        self.status.setText("Starting analysis…" if analyze else "Starting validation…")
        self.bar.setRange(0, 0)
        self.log.setPlainText(f"{self.registry.path}\n{description}")
        job.start()

    @Slot(object)
    def report(self, event: Progress) -> None:
        if self.job is None or self.job.cancel.is_set():
            return
        parts = [
            event.stage.replace("_", " ").capitalize(),
            f"{event.completed}/{event.total}",
        ]
        if event.recording:
            parts.append(label(event.recording))
        if event.stack:
            parts.append(event.stack.stack_id)
        if event.metric_id:
            parts.append(event.metric_id)
        self.status.setText("   ·   ".join(parts))
        self.bar.setRange(0, max(1, event.total))
        self.bar.setValue(event.completed)

    def request_cancel(self) -> None:
        if self.job is not None:
            self.job.cancel.set()
            self.stop.setEnabled(False)
            self.status.setText(
                "Cancellation requested. Waiting for the next checkpoint…"
            )

    @Slot()
    def finished(self) -> None:
        job = self.job
        self.job = None
        self.directory = job.directory
        self.log.appendPlainText(job.details)
        action = "Validation" if job.output is None else "Analysis"
        self.status.setText(f"{action} {job.status}")
        self.bar.setRange(0, 1)
        self.bar.setValue(int(job.status == "complete"))
        self.stop.setEnabled(False)
        self.view.setEnabled(self.directory is not None)
        self.enable_actions()
        self.busy.emit(False)
        job.deleteLater()
