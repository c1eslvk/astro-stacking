"""Desktop forms for project creation, provenance and explicit stack mapping."""

import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QWidget,
)

from ..domain import DatasetRole, RecordingId, Registry, RegistryRecording
from ..storage.project import (
    Assignment,
    add_recording,
    add_session,
    import_stacks,
)
from ..storage.tiff import TiffHeader, inspect_tiff


class Form(QDialog):
    def __init__(self, parent: QWidget, title: str, registry: Registry) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.registry = registry
        self.identity: RecordingId | None = None
        self.form = QFormLayout(self)
        self.resize(450, 200)

    def finish(self) -> None:
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)

    def submit(self) -> None:
        try:
            self.registry = self.save()
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, "Check project details", str(error))
            return
        self.accept()

    def save(self) -> Registry:
        raise NotImplementedError


class SessionForm(Form):
    def __init__(self, parent: QWidget, registry: Registry) -> None:
        super().__init__(parent, "Add session", registry)
        self.target = QComboBox()
        self.target.setEditable(True)
        self.target.addItems(
            list(
                dict.fromkeys(
                    [o.object_id for o in registry.objects]
                    + ["jupiter", "saturn", "moon"]
                )
            )
        )
        self.session = QLineEdit()
        self.form.addRow("Object ID", self.target)
        self.form.addRow("Session ID", self.session)
        self.finish()

    def save(self) -> Registry:
        return add_session(
            self.registry,
            self.target.currentText().strip(),
            self.session.text().strip(),
        )


class RecordingForm(Form):
    def __init__(self, parent: QWidget, registry: Registry) -> None:
        super().__init__(parent, "Add recording", registry)
        self.session = QComboBox()
        for obj in registry.objects:
            for session in obj.sessions:
                self.session.addItem(
                    f"{obj.object_id} / {session.session_id}",
                    (obj.object_id, session.session_id),
                )
        self.session.setCurrentIndex(self.session.count() - 1)
        self.name = QLineEdit()
        self.role = QComboBox()
        for role in sorted(registry.expected_percentages):
            self.role.addItem(role.value, role)
        self.form.addRow("Object / session", self.session)
        self.form.addRow("Recording ID", self.name)
        self.form.addRow("Role", self.role)
        self.form.addRow(
            QLabel("Optional acquisition details · leave unknown values blank")
        )
        self.fields = {}
        for key, label in (
            ("capture_time", "Observation date / time"),
            ("source_mov", "Source recording"),
            ("equipment", "Camera / equipment"),
            ("optics", "Optics"),
            ("iso", "ISO"),
            ("exposure_seconds", "Exposure (s)"),
            ("fps", "Frames per second"),
            ("original_frame_count", "Original frames"),
            ("eligible_frame_pool", "Eligible frames"),
            ("deviations", "Notes"),
            ("lunar_feature", "Lunar feature"),
            ("lunar_illumination", "Phase / illumination"),
        ):
            field = QLineEdit()
            self.fields[key] = field
            self.form.addRow(label, field)
        self.session.currentIndexChanged.connect(self.lunar_fields)
        self.lunar_fields()
        self.finish()

    def lunar_fields(self) -> None:
        moon = bool(
            self.session.currentData()
            and self.session.currentData()[0].casefold() == "moon"
        )
        for key in ("lunar_feature", "lunar_illumination"):
            self.form.setRowVisible(self.fields[key], moon)
            self.fields[key].setEnabled(moon)

    def save(self) -> Registry:
        self.identity = RecordingId(
            *self.session.currentData(), self.name.text().strip()
        )
        metadata = {
            key: w.text().strip()
            for key, w in self.fields.items()
            if w.isEnabled() and w.text().strip()
        }
        for key in ("original_frame_count", "eligible_frame_pool"):
            if key in metadata:
                metadata[key] = int(metadata[key])
        return add_recording(
            self.registry, self.identity, DatasetRole(self.role.currentText()), metadata
        )


class ImportForm(Form):
    def __init__(
        self, parent: QWidget, registry: Registry, record: RegistryRecording
    ) -> None:
        super().__init__(parent, "Import TIFFs", registry)
        self.setWindowTitle(
            f"Import TIFFs · {record.id.object_id} / {record.id.session_id} / {record.id.recording_id} · {record.role.value}"
        )
        self.record = record
        self.identity = record.id
        self.resize(870, 430)
        self.options: dict[Path, TiffHeader] = {}
        self.inputs = {}
        self.form.addRow(
            QLabel(
                "Confirm each percentage for this recording. Known frame counts are optional."
            )
        )
        choose = QPushButton("Select TIFF files…")
        choose.clicked.connect(self.choose)
        self.form.addRow(choose)
        expected = registry.expected_percentages[record.role]
        table = QTableWidget(len(expected), 4)
        table.setHorizontalHeaderLabels(
            ["TIFF file", "Format / size", "SHA-256", "Selected frames"]
        )
        table.setVerticalHeaderLabels(
            [f"{p}%" + (" · ref" if p == 100 else "") for p in expected]
        )
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.form.addRow(table)
        for i, p in enumerate(expected):
            existing = next((s for s in record.stacks if s.retained_percent == p), None)
            if existing:
                label = QLabel(existing.path.name)
                label.setTextFormat(Qt.TextFormat.PlainText)
                label.setToolTip(str(existing.path))
                table.setCellWidget(i, 0, label)
                table.setCellWidget(i, 1, QLabel("Already registered"))
                table.setCellWidget(
                    i, 2, QLabel(str(existing.metadata.get("tiff_sha256", "—"))[:16])
                )
                table.setCellWidget(
                    i,
                    3,
                    QLabel(
                        "—"
                        if existing.selected_frame_count is None
                        else str(existing.selected_frame_count)
                    ),
                )
                continue
            box = QComboBox()
            box.addItem("Missing")
            size, digest, frames = QLabel(), QLabel(), QLineEdit()
            self.inputs[p] = (box, size, digest, frames)
            for col, widget in enumerate(self.inputs[p]):
                table.setCellWidget(i, col, widget)
            box.currentIndexChanged.connect(self.refresh)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.TextFormat.PlainText)
        self.form.addRow(self.note)
        self.finish()
        self.refresh()

    def choose(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select variants of one recording",
            str(self.registry.path.parent),
            "TIFF (*.tif *.tiff)",
        )
        if paths:
            self.load([Path(path) for path in paths])

    def load(self, paths: list[Path]) -> None:
        errors = []
        for path in paths:
            if path in self.options:
                continue
            try:
                self.options[path] = inspect_tiff(path, fingerprint=True)
            except (ValueError, OSError) as error:
                errors.append(str(error))
                continue
            for p, (box, *_) in self.inputs.items():
                box.addItem(path.name, path)
                box.setItemData(box.count() - 1, str(path), Qt.ItemDataRole.ToolTipRole)
                if box.currentIndex() == 0 and re.search(
                    rf"(?:^|[_ -])(?:p|AS_P)?0*{re.escape(str(p))}%?$", path.stem, re.I
                ):
                    box.setCurrentIndex(box.count() - 1)
        self.refresh()
        if errors:
            QMessageBox.warning(self, "Unsupported files", "\n".join(errors))

    def refresh(self) -> None:
        chosen = []
        sizes = set()
        for box, size, digest, _ in self.inputs.values():
            path = box.currentData()
            header = self.options.get(path)
            box.setToolTip(str(path or ""))
            size.setText(
                f"RGB16 · {header.size.width} × {header.size.height}" if header else "—"
            )
            digest.setText(header.sha256[:16] + "…" if header else "—")
            digest.setToolTip(header.sha256 if header else "")
            if header:
                chosen.append(path)
                sizes.add(header.size)
        message = f"{len(chosen)} mapped · {len(set(self.options) - set(chosen))} unused. Only mapped files will be linked."
        if len(set(chosen)) < len(chosen) or len(sizes) > 1:
            message += " Conflict: repeated file or different dimensions."
        self.note.setText(message)

    def save(self) -> Registry:
        rows = []
        for p, (box, _, _, frames) in self.inputs.items():
            path = box.currentData()
            count = frames.text().strip()
            if path:
                if count and not count.isdecimal():
                    raise ValueError(
                        f"{p}% requires a whole nonnegative frame count or an empty field."
                    )
                rows.append(
                    Assignment(
                        p, path, self.options[path], int(count) if count else None
                    )
                )
            elif count:
                raise ValueError(f"{p}% has a frame count without a TIFF.")

        def confirm(warnings: list[str]) -> bool:
            return (
                QMessageBox.question(
                    self,
                    "Review import warnings",
                    "\n".join(warnings) + "\nContinue with these links?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                == QMessageBox.StandardButton.Yes
            )

        return import_stacks(self.registry, self.record, rows, confirm=confirm)
