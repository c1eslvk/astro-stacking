"""Desktop review of a single registry and recording at a time."""

from dataclasses import asdict
from functools import partial
from pathlib import Path

from PySide6.QtCore import QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..analysis import lunar
from ..analysis.contrast import PRIMARY
from ..domain import (
    Finding,
    RecordingId,
    Registry,
    RegistryRecording,
    RegistryStack,
    RoiSelection,
    StackId,
    VariantFinding,
)
from ..storage.inspection import RecordingInspection, inspect_recording_inputs
from ..storage.project import create_project
from ..storage.registry import read_registry, resolve_scope
from ..storage.roi import clear_roi, save_roi
from ..storage.tiff import StackReadError, decode_tiff
from .editor import Editor
from .execution import RunPanel
from .preview import Camera, Preview
from .project import Form, ImportForm, RecordingForm, SessionForm
from .quick import Quick
from .repeatability import Repeatability
from .results import Results


def stack_label(stack: RegistryStack) -> str:
    return f"{stack.retained_percent}%  ·  {stack.id.stack_id}"


def finding_label(finding: Finding | VariantFinding) -> str:
    scope = ""
    if isinstance(finding, VariantFinding):
        scope = ", ".join(s.id.stack_id for s in finding.sources)
    elif isinstance(finding.subject, StackId):
        scope = finding.subject.stack_id
    prefix = f"{scope} · " if scope else ""
    return f"{prefix}{finding.reason.code} — {finding.reason.explanation}"


class ReviewWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Stack review")
        self.resize(1250, 780)
        self.registry: Registry | None = None
        self.record: RegistryRecording | None = None
        self.check: RecordingInspection | None = None
        self.dirty = False
        self.seen: dict[str, str] = {}
        self.camera = Camera()
        self.needs_fit = True
        self.editor = Editor()
        self.basis = QComboBox()
        self.basis.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.tree = QTreeWidget()
        self.tree.setHeaderLabel("Experiment")
        self.tree.setHorizontalScrollMode(QTreeWidget.ScrollMode.ScrollPerPixel)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(
            0, self.tree.header().ResizeMode.ResizeToContents
        )
        self.compare = QCheckBox("Compare")
        self.gain = QDoubleSpinBox()
        self.gain.setRange(0.01, 256)
        self.gain.setValue(1)
        self.gain.setSingleStep(0.25)
        self.gain.setPrefix("Gain  ×")
        self.scale = QLabel("100%")
        self.panes = [Preview(self.camera), Preview(self.camera)]
        self.choices = [QComboBox(), QComboBox()]
        self.contrast_labels = [QLabel(), QLabel()]
        self.findings = QPlainTextEdit()
        self.findings.setReadOnly(True)
        self.findings.setMaximumHeight(110)
        self.state = QLabel()
        self.state.setWordWrap(True)
        self.save_button = QPushButton("Save pending")
        self.verify_button = QPushButton("Verify and save…")
        self.verify_button.setStyleSheet(
            "QPushButton:enabled { background: #12645c; color: white; padding: 7px; border-radius: 3px; }"
        )
        splitter = QSplitter()
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.execution = RunPanel()
        self.results = Results()
        self.tabs.addTab(splitter, "Stack review")
        self.tabs.addTab(self.execution, "Validate and analyze")
        self.tabs.addTab(self.results, "Saved runs")
        self.repeatability = Repeatability()
        self.tabs.addTab(self.repeatability, "Repeatability")
        self.quick = Quick()
        from PySide6.QtWidgets import QScrollArea

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.quick)
        self.tabs.addTab(scroll, "Quick Compare")
        self.repeatability.busy.connect(self.set_h3_busy)
        self.tabs.currentChanged.connect(self.update_contrast)
        self.execution.busy.connect(self.set_busy)
        self.execution.open_run.connect(self.show_run)
        left, middle, right = QWidget(), QWidget(), QWidget()
        for panel in (left, middle, right):
            splitter.addWidget(panel)
        splitter.setChildrenCollapsible(False)
        nav = QVBoxLayout(left)
        open_button = QPushButton("Open registry…")
        open_button.clicked.connect(self.choose_file)
        new = QPushButton("New project…")
        new.clicked.connect(self.new_project)
        nav.addWidget(new)
        nav.addWidget(open_button)
        self.session_button = QPushButton("Add session…")
        self.recording_button = QPushButton("Add recording…")
        self.import_button = QPushButton("Import TIFFs…")
        self.info_button = QPushButton("Recording details…")
        for button, form in (
            (self.session_button, SessionForm),
            (self.recording_button, RecordingForm),
            (self.import_button, ImportForm),
        ):
            button.clicked.connect(partial(self.edit_project, form))
            nav.addWidget(button)
        self.info_button.clicked.connect(self.details)
        nav.addWidget(self.info_button)
        revise = QPushButton("Edit copy / import logs…")
        revise.clicked.connect(self.revise)
        nav.addWidget(revise)
        nav.addWidget(self.tree)
        center = QVBoxLayout(middle)
        tools = QHBoxLayout()
        fit = QPushButton("Fit")
        fit.clicked.connect(self.fit)
        actual = QPushButton("1:1")
        actual.clicked.connect(self.actual_size)
        for widget in (self.compare, fit, actual, self.scale, self.gain):
            tools.addWidget(widget)
        center.addLayout(tools)
        self.views = views = QHBoxLayout()
        center.addLayout(views, 1)
        for i, (choice, pane) in enumerate(zip(self.choices, self.panes, strict=True)):
            column = QVBoxLayout()
            views.addLayout(column, 1)
            column.addWidget(choice)
            column.addWidget(self.contrast_labels[i])
            self.contrast_labels[i].setWordWrap(True)
            self.contrast_labels[i].hide()
            column.addWidget(pane, 1)
            choice.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            choice.currentIndexChanged.connect(lambda _, index=i: self.load_pane(index))
            pane.changed.connect(self.redraw)
            pane.rectangle.connect(partial(self.add_rectangle, i))
            pane.displayed.connect(partial(self.displayed, i))
        center.addWidget(
            QLabel("Wheel to zoom   ·   Right drag to pan   ·   Left drag to add ROI")
        )
        center.addWidget(QLabel("Recording checks on load"))
        center.addWidget(self.findings)
        edit = QVBoxLayout(right)
        edit.addWidget(QLabel("ROI basis"))
        edit.addWidget(self.basis)
        edit.addWidget(QLabel("Regions   /   source pixels"))
        edit.addWidget(self.editor)
        suggest = QPushButton("Suggest selected ROI…")
        suggest.clicked.connect(self.suggest)
        edit.addWidget(suggest)
        edit.addStretch()
        edit.addWidget(self.state)
        edit.addWidget(self.save_button)
        edit.addWidget(self.verify_button)
        splitter.setSizes([210, 750, 290])
        self.editor.edited.connect(self.edited)
        self.editor.highlight.connect(self.redraw)
        self.basis.currentIndexChanged.connect(self.edited)
        self.gain.valueChanged.connect(self.adjust_gain)
        self.compare.toggled.connect(self.toggle)
        self.tree.currentItemChanged.connect(self.navigate)
        self.save_button.clicked.connect(lambda: self.save(False))
        self.verify_button.clicked.connect(self.confirm)
        self.toggle(False)
        self.update_status()
        self.statusBar().showMessage(
            "Create a project or open an experiment registry to begin."
        )

    def discard(self) -> bool:
        return (
            not self.dirty
            or QMessageBox.question(
                self,
                "Unsaved regions",
                "Discard the unsaved ROI changes?",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Discard
        )

    def set_h3_busy(self, busy: bool) -> None:
        self.tabs.setTabEnabled(4, not busy)
        for index in range(3):
            self.tabs.setTabEnabled(index, not busy)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.repeatability.job is not None:
            event.ignore()
            self.statusBar().showMessage("Wait for the repeatability report to finish.")
            return
        if self.execution.job is not None:
            event.ignore()
            self.tabs.setCurrentWidget(self.execution)
            self.statusBar().showMessage(
                "Wait for the operation to finish or request cancellation before closing."
            )
            return
        if not self.discard():
            event.ignore()

    def set_busy(self, busy: bool) -> None:
        self.tabs.setTabEnabled(4, not busy)
        self.tabs.setTabEnabled(0, not busy)
        self.tabs.setTabEnabled(2, not busy)
        self.tabs.setTabEnabled(3, not busy)
        if busy:
            self.statusBar().showMessage("Operation in progress")
        else:
            self.statusBar().clearMessage()

    def show_run(self, directory: Path) -> None:
        self.tabs.setCurrentWidget(self.results)
        self.results.history.setCurrentIndex(-1)
        self.results.open(directory)

    def new_project(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Create a new project", "experiment.json", "Registry (*.json)"
        )
        if not path:
            return
        text, ok = QInputDialog.getText(
            self,
            "Retention settings",
            "Expected percentages for main and pilot recordings",
            text="5, 10, 25, 50, 75, 100",
        )
        if not ok or not self.discard():
            return
        try:
            project = create_project(
                Path(path), tuple(int(token) for token in text.split(","))
            )
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, "Cannot create project", str(error))
            return
        self.display_project(project)

    def edit_project(self, form: type[Form]) -> None:
        if self.registry is None or self.dirty:
            return
        dialog = (
            form(self, self.registry, self.record)
            if form is ImportForm
            else form(self, self.registry)
        )
        if isinstance(dialog, RecordingForm):
            item = self.tree.currentItem()
            if item and item.parent():
                group = item
                while group.parent().parent():
                    group = group.parent()
                for index in range(dialog.session.count()):
                    if dialog.session.itemData(index) == (
                        group.parent().text(0),
                        group.text(0),
                    ):
                        dialog.session.setCurrentIndex(index)
                        break
        if dialog.exec():
            self.display_project(dialog.registry, dialog.identity)
            if isinstance(dialog, SessionForm):
                for i in range(self.tree.topLevelItemCount()):
                    obj = self.tree.topLevelItem(i)
                    if obj.text(0) == dialog.target.currentText().strip():
                        self.tree.setCurrentItem(obj.child(obj.childCount() - 1))
                        break
        dialog.deleteLater()

    def revise(self) -> None:
        from .revision import Revision

        if not self.record or self.dirty:
            QMessageBox.warning(
                self,
                "Edit copy",
                "Select a recording and save pending ROI changes first.",
            )
            return
        dialog = Revision(self, self.registry, self.record)
        if dialog.exec():
            self.display_project(dialog.registry, self.record.id)
            self.results.message.setText(
                "Project revision opened. Previous results are historical. Validate the new copy."
            )

    def details(self) -> None:
        if not self.record:
            return
        rec = self.record
        reasons = rec.metadata.get("missing_reasons", {})
        lines = [
            f"{key}: {value if value is not None else reasons.get(key, 'Unknown')}"
            for key, value in rec.metadata.items()
            if key != "missing_reasons"
        ]
        for stack in rec.stacks:
            count = stack.selected_frame_count
            lines.append(
                f"{stack.retained_percent}% · {stack.source_path} · selected frames: {count if count is not None else stack.missing_reason or 'Unknown'}"
            )
        box = QMessageBox(self)
        box.setWindowTitle("Recording details")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(
            f"{rec.id.object_id} / {rec.id.session_id} / {rec.id.recording_id} · {rec.role.value}"
        )
        box.setDetailedText("\n".join(lines))
        box.exec()

    def choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open experiment", "", "Registry (*.json);;All files (*)"
        )
        if path:
            self.open_registry(Path(path))

    def open_registry(self, path: Path) -> None:
        try:
            registry = read_registry(path)
        except ValueError as error:
            QMessageBox.warning(self, "Cannot open registry", str(error))
            return
        if not self.discard():
            return
        self.display_project(registry)

    def display_project(
        self, registry: Registry, focus: RecordingId | None = None
    ) -> None:
        self.registry = registry
        self.setWindowTitle(f"{registry.path.name} — Stack review")
        self.dirty = False
        self.tree.clear()
        self.load_record(None)
        first = None
        for obj in registry.objects:
            parent = QTreeWidgetItem(self.tree, [obj.object_id])
            for session in obj.sessions:
                group = QTreeWidgetItem(parent, [session.session_id])
                for rec in session.recordings:
                    item = QTreeWidgetItem(group, [rec.id.recording_id])
                    item.setData(0, Qt.ItemDataRole.UserRole, (rec.id, None))
                    if first is None or rec.id == focus:
                        first = item
                    for i, stack in enumerate(rec.stacks):
                        child = QTreeWidgetItem(item, [stack_label(stack)])
                        child.setData(0, Qt.ItemDataRole.UserRole, (rec.id, i))
                        child.setToolTip(0, stack.source_path)
        self.tree.expandToDepth(1)
        if first is not None:
            self.tree.setCurrentItem(first)
        else:
            self.statusBar().showMessage("No recordings registered.")

    def navigate(
        self, item: QTreeWidgetItem | None, previous: QTreeWidgetItem | None
    ) -> None:
        target = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        if item is None:
            return
        if target is None:
            if not self.discard():
                with QSignalBlocker(self.tree):
                    self.tree.setCurrentItem(previous)
                return
            self.load_record(None)
            self.statusBar().showMessage("Select a recording or add one to a session.")
            return
        identity, index = target
        if self.record is None or self.record.id != identity:
            if not self.discard():
                with QSignalBlocker(self.tree):
                    self.tree.setCurrentItem(previous)
                return
            self.load_record(identity, index)
        elif index is not None:
            self.choices[0].setCurrentIndex(index)

    def load_record(
        self, identity: RecordingId | None, index: int | None = None
    ) -> None:
        self.dirty = False
        self.seen.clear()
        self.needs_fit = True
        self.record = self.check = None
        for box in [*self.choices, self.basis]:
            with QSignalBlocker(box):
                box.clear()
        for pane in self.panes:
            pane.display(None, "No stack selected")
        self.editor.reset([])
        self.findings.clear()
        if identity is None:
            self.refresh()
            return
        (rec,) = resolve_scope(self.registry, recording=identity)
        self.record = rec
        self.check = inspect_recording_inputs(
            self.registry, rec, fingerprint_inputs=True
        )
        roi = self.check.roi
        self.editor.reset(list(roi.regions) if roi else [])
        headers = self.check.headers
        preferred = next(
            (h for h in headers if h.stack.retained_percent == 100),
            next(iter(headers), None),
        )
        with QSignalBlocker(self.basis):
            for h in headers:
                self.basis.addItem(stack_label(h.stack))
            desired = (
                roi.basis_stack_id
                if roi
                else preferred.stack.id.stack_id
                if preferred
                else None
            )
            self.basis.setCurrentIndex(
                next(
                    (
                        i
                        for i, h in enumerate(headers)
                        if h.stack.id.stack_id == desired
                        and (not roi or h.header.size == roi.size)
                    ),
                    -1,
                )
            )
            self.basis.setPlaceholderText("Choose available basis")
        initial = index
        if initial is None:
            basis = self.basis.currentIndex()
            anchor = headers[basis] if basis >= 0 else preferred
            initial = rec.stacks.index(anchor.stack) if anchor else 0
        for n, box in enumerate(self.choices):
            with QSignalBlocker(box):
                box.addItems([stack_label(s) for s in rec.stacks])
                box.setCurrentIndex(
                    (initial + n) % len(rec.stacks) if rec.stacks else -1
                )
            self.load_pane(n)
        self.findings.setPlainText(
            "\n".join(
                [
                    *map(finding_label, self.check.findings),
                    *(
                        f"Warning {w.code} — {w.explanation}"
                        for w in self.check.warnings
                    ),
                ]
            )
            or "No inspection findings."
        )
        self.statusBar().showMessage(
            f"{identity.object_id} / {identity.session_id} / {identity.recording_id}   ·   {rec.role.value}   ·   {self.registry.path}"
        )

    def toggle(self, enabled: bool) -> None:
        self.views.setStretch(1, int(enabled))
        self.choices[1].setVisible(enabled)
        self.panes[1].setVisible(enabled)
        self.load_pane(1)

    def load_pane(self, n: int) -> None:
        pane = self.panes[n]
        box = self.choices[n]
        pane.display(None, "No preview available")
        if box.currentIndex() >= 0 and (n == 0 or self.compare.isChecked()):
            stack = self.record.stacks[box.currentIndex()]
            box.setToolTip(stack.source_path)
            header = next(
                (h.header for h in self.check.headers if h.stack is stack), None
            )
            if header:
                try:
                    pane.display(decode_tiff(stack.path, expected_sha256=header.sha256))
                    if self.needs_fit:
                        self.fit()
                        self.needs_fit = False
                except StackReadError as error:
                    pane.display(None, error.reason.explanation)
        self.refresh()

    def add_rectangle(
        self, index: int, x: int, y: int, width: int, height: int
    ) -> None:
        stack = self.record.stacks[self.choices[index].currentIndex()]
        basis = next(i for i, h in enumerate(self.check.headers) if h.stack is stack)
        if basis != self.basis.currentIndex():
            if (
                self.editor.regions
                and QMessageBox.question(
                    self,
                    "Change ROI basis?",
                    f"Use {stack_label(stack)} as the basis for all regions and add this rectangle?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                != QMessageBox.StandardButton.Yes
            ):
                return
            self.basis.setCurrentIndex(basis)
        self.editor.add(x, y, width, height)

    def displayed(self, index: int) -> None:
        stack = self.record.stacks[self.choices[index].currentIndex()]
        if stack.id.stack_id not in self.seen:
            header = next(h.header for h in self.check.headers if h.stack is stack)
            self.seen[stack.id.stack_id] = header.sha256
            self.update_status()

    def refresh(self) -> None:
        self.execution.set_source(
            self.registry, self.record.id if self.record else None, self.dirty
        )
        self.update_status()
        self.redraw()

    def update_contrast(self) -> None:
        """Show only verified primary results bound to the displayed review scope."""
        for label in self.contrast_labels:
            label.hide()
            label.clear()
        if (
            self.dirty
            or not self.check
            or not self.check.verified
            or self.results.study
        ):
            return
        saved = self.results.saved
        if saved.get("status") != "complete":
            return
        identity = asdict(self.record.id)
        for rec in saved["recordings"]:
            if rec["recording"] != identity or rec["role"] != self.record.role:
                continue
            if (
                rec["inspection"].get("review_scope_sha256")
                != self.check.review_scope_sha256
            ):
                return
            scores = {
                (v["stack"]["stack_id"], v["metric_id"]): v
                for v in rec.get("verification", [])
                if v["metric_id"] in (PRIMARY, lunar.SHARP, lunar.NOISE)
                and not v["failure"]
            }
            for box, pane, label in zip(
                self.choices, self.panes, self.contrast_labels, strict=True
            ):
                if box.currentIndex() < 0 or pane.pixels is None:
                    continue
                stack = self.record.stacks[box.currentIndex()]
                lines = []
                for name, key in (("S", lunar.SHARP), ("N", lunar.NOISE)):
                    item = scores.get((stack.id.stack_id, key))
                    if item and item.get("primary") is not None:
                        change = item.get("primary_delta")
                        diff = "—" if change is None else f"{change:+.5g}"
                        lines.append(f"{name} {item['primary']:.5g} · Δ{name} {diff}")
                score = scores.get((stack.id.stack_id, PRIMARY))
                if score and score.get("primary") is not None:
                    delta = score.get("primary_delta")
                    change = "—" if delta is None else f"{100 * delta:+.4f} pp"
                    lines.append(f"C (5×5) {100 * score['primary']:.4f}% · ΔC {change}")
                if lines:
                    label.setText("\n".join(lines))
                    label.setToolTip(saved["run_id"])
                    label.show()
            return

    def update_status(self) -> None:
        self.update_contrast()
        active = self.check is not None
        self.session_button.setEnabled(bool(self.registry) and not self.dirty)
        self.recording_button.setEnabled(
            bool(self.registry and any(o.sessions for o in self.registry.objects))
            and not self.dirty
        )
        available = active and any(
            p not in {s.retained_percent for s in self.record.stacks}
            for p in self.registry.expected_percentages[self.record.role]
        )
        self.import_button.setEnabled(available and not self.dirty)
        self.import_button.setToolTip(
            "Add missing variants to the active recording."
            if available
            else "Select a recording with missing variants."
        )
        self.info_button.setEnabled(active)
        can_save = (
            active and bool(self.editor.regions) and self.basis.currentIndex() >= 0
        )
        clearing = (
            active
            and self.dirty
            and not self.editor.regions
            and self.record.roi is not None
        )
        self.save_button.setText("Clear saved ROI…" if clearing else "Save pending")
        self.save_button.setEnabled(can_save or clearing)
        if active:
            status = (
                "Edited · pending"
                if self.dirty
                else "Verified on load"
                if self.check.verified
                else "Pending review"
            )
            self.state.setText(
                f"{status}\nDisplayed {len(self.seen)} of {len(self.check.headers)} supported stacks\nUse Fit to show all regions."
            )
        else:
            self.state.clear()
        self.verify_button.setEnabled(
            can_save and len(self.seen) == len(self.check.headers)
        )

    def suggest(self) -> None:
        from .assist import assist

        if (
            not self.record
            or self.basis.currentIndex() < 0
            or self.choices[0].currentIndex() < 0
            or self.check.headers[self.basis.currentIndex()].stack
            is not self.record.stacks[self.choices[0].currentIndex()]
        ):
            QMessageBox.warning(
                self, "ROI basis", "Show the selected basis in the left pane first."
            )
            return
        assist(self.editor, self.panes[0].pixels, self.record.id.object_id.casefold())

    def edited(self) -> None:
        self.seen.clear()
        self.dirty = bool(self.editor.regions) or self.record.roi is not None
        self.refresh()

    def redraw(self) -> None:
        self.scale.setText(f"{100 * self.camera.zoom:.1f}%")
        for pane in self.panes:
            pane.regions = self.editor.regions
            pane.selected = self.editor.rows.currentRow()
            pane.update()

    def fit(self) -> None:
        pane = next((p for p in self.panes if p.pixels is not None), None)
        if pane:
            w, h = pane.image.width(), pane.image.height()
            self.camera.center = QPointF(w / 2, h / 2)
            self.camera.zoom = min(256, 0.96 * min(pane.width() / w, pane.height() / h))
            self.redraw()

    def actual_size(self) -> None:
        self.camera.zoom = 1
        self.redraw()

    def adjust_gain(self, value: float) -> None:
        self.camera.gain = value
        for pane in self.panes:
            pane.render_image()

    def confirm(self) -> None:
        if (
            QMessageBox.question(
                self,
                "Verify ROI",
                "Have you checked object position, scale and coverage of every region on all displayed stacks? Save this review for the available subset?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.save(True)

    def save(self, verified: bool) -> None:
        try:
            if not self.editor.regions:
                if (
                    verified
                    or QMessageBox.question(
                        self,
                        "Clear saved ROI?",
                        "Remove all saved regions and verification for this recording?",
                        QMessageBox.StandardButton.Yes
                        | QMessageBox.StandardButton.Cancel,
                        QMessageBox.StandardButton.Cancel,
                    )
                    != QMessageBox.StandardButton.Yes
                ):
                    return
                self.registry = clear_roi(self.registry, self.record.id)
            else:
                basis = self.check.headers[self.basis.currentIndex()]
                selection = RoiSelection(
                    basis.stack.id.stack_id,
                    basis.header.size,
                    tuple(self.editor.regions),
                )
                self.registry = save_roi(
                    self.registry,
                    self.record.id,
                    selection,
                    reviewed=self.seen if verified else None,
                )
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Cannot save ROI", str(error))
            return
        self.load_record(self.record.id, self.choices[0].currentIndex())
