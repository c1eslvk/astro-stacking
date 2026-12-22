"""Review recognized fields before saving a new project file."""

import json
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..domain import Registry, RegistryRecording
from ..storage.revision import location, parse_log, revision


class Revision(QDialog):
    def __init__(
        self, parent: QWidget, registry: Registry, record: RegistryRecording
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit a project copy · " + record.id.recording_id)
        self.resize(690, 550)
        self.registry = registry
        self.record = record
        self.changes = {}
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Project notes"))
        self.notes = QLineEdit(str(registry.study_metadata.get("project_notes", "")))
        layout.addWidget(self.notes)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        self.metadata = QPlainTextEdit()
        self.session = QPlainTextEdit()
        base = location(registry, record.id.object_id, record.id.session_id)
        for widget, name, data in [
            (self.metadata, "Recording metadata · JSON", record.metadata),
            (
                self.session,
                "Session metadata · JSON",
                registry.objects[base[1]].sessions[base[3]].metadata,
            ),
        ]:
            widget.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
            tabs.addTab(widget, name)
        log = QPushButton("Preview PIPP / AutoStakkert…")
        log.clicked.connect(self.preview)
        layout.addWidget(log)
        self.stack = QComboBox()
        for s in record.stacks:
            self.stack.addItem(f"{s.retained_percent}% · {s.path}")
        layout.addWidget(self.stack)
        change = QPushButton("Replace selected TIFF link…")
        change.clicked.connect(self.replace)
        layout.addWidget(change)
        hint = QLabel(
            "Replacing files clears ROI review, counts and stack metadata for replaced links in the new copy. Prior results remain historical. Verify changes and validate again."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        save = QPushButton("Save and open new revision")
        save.clicked.connect(self.save)
        layout.addWidget(save)

    def replace(self) -> None:
        i = self.stack.currentIndex()
        if i >= 0:
            file = QFileDialog.getOpenFileName(
                self, "New link", "", "TIFF (*.tif *.tiff)"
            )[0]
            if file:
                self.changes[i] = Path(file)
                self.stack.setItemText(
                    i, f"{self.record.stacks[i].retained_percent}% → {file}"
                )

    def preview(self) -> None:
        file = QFileDialog.getOpenFileName(
            self, "Choose one log", "", "Logs (*.txt *.as3 *.log)"
        )[0]
        if not file:
            return
        try:
            item = parse_log(Path(file))
            data = json.loads(self.metadata.toPlainText())
            if not isinstance(data, dict):
                raise ValueError("Use a recording metadata object.")
            lines = [
                self.record.id.recording_id
                + " · Check source identity. Conflicts keep existing values."
            ]
            for k, v in item["fields"].items():
                conflict = data.get(k) is not None and data[k] != v
                lines.append(
                    f"{k}: {v}" + (f" · conflict with {data[k]}" if conflict else "")
                )
                if not conflict:
                    data[k] = v
                    data.get("missing_reasons", {}).pop(k, None)
            if (
                data.get("as_input_count")
                and data.get("pipp_output_count")
                and data["as_input_count"] != data["pipp_output_count"]
            ):
                lines.append("Warning · PIPP output differs from AutoStakkert input.")
            if (
                QMessageBox.question(
                    self,
                    "Apply to draft?",
                    chr(10).join(lines),
                    QMessageBox.Yes | QMessageBox.Cancel,
                    QMessageBox.Cancel,
                )
                == QMessageBox.Yes
            ):
                data.setdefault("log_history", []).append(item)
                self.metadata.setPlainText(
                    json.dumps(data, ensure_ascii=False, indent=2)
                )
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            QMessageBox.warning(self, "Log unavailable", str(exc))

    def save(self) -> None:
        try:
            session, metadata = [
                json.loads(w.toPlainText()) for w in (self.session, self.metadata)
            ]
            if not isinstance(session, dict) or not isinstance(metadata, dict):
                raise ValueError("Use JSON objects for metadata.")
            self.registry = revision(
                self.registry,
                self.record,
                self.notes.text(),
                session,
                metadata,
                self.changes,
            )
            self.accept()
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, "Revision failed", str(exc))
