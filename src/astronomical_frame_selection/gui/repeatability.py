"""Review a frozen H3 plan and explore saved changes without opening TIFFs."""

import json
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..reporting.repeatability import compute, export, figure
from ..storage.repeatability import check_destination, draft, load, prepare
from .results import Plot, display

FIELDS = (
    "target",
    "event",
    "date",
    "stratum",
    "review",
    "note",
    "recording",
    "family",
    "session",
    "role",
    "flags",
    "errors",
    "source",
)


class Work(QThread):
    def __init__(self, task: Callable):
        super().__init__()
        self.task = task
        self.result = None
        self.error = ""

    def run(self) -> None:
        try:
            self.result = self.task()
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


class Repeatability(QWidget):
    busy = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.job = None
        self.records = []
        self.cohort = None
        self.tables = {}
        self.plan = {}
        layout = QVBoxLayout(self)
        buttons = QHBoxLayout()
        for text, action in (
            ("Add sources…", self.add),
            ("Missing event…", self.missing),
            ("Open plan…", self.open_plan),
            ("Save plan…", self.save),
            ("Review results", self.calculate),
            ("Export report…", self.publish),
            ("XLSX / SVG / PDF…", self.bundle),
        ):
            button = QPushButton(text)
            button.clicked.connect(action)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        controls = QHBoxLayout()
        self.grid = QLineEdit("5, 10, 25, 50, 75, 100")
        self.s = QLineEdit("0")
        self.n = QLineEdit("0")
        for label, field in (
            ("Settings (%)", self.grid),
            ("Neutral S (code²/px²)", self.s),
            ("Neutral N (code)", self.n),
        ):
            controls.addWidget(QLabel(label))
            controls.addWidget(field)
        layout.addLayout(controls)
        self.message = QLabel(
            "Add run.json or a verified D74 manifest.json. Source images are not required."
        )
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.message)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        review = QWidget()
        box = QVBoxLayout(review)
        note = QLabel(
            "Enter an observing date (YYYY-MM-DD) and one event ID per night. Use a separate stratum for incompatible conditions. Include only after checking acquisition, ROI and flags. Explain exclusions, lunar reviews and D74 compatibility in Note."
        )
        note.setWordWrap(True)
        box.addWidget(note)
        self.inputs = QTableWidget(0, len(FIELDS))
        self.inputs.setHorizontalHeaderLabels([k.title() for k in FIELDS])
        self.inputs.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.inputs.setAlternatingRowColors(True)
        box.addWidget(self.inputs)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(122)
        box.addWidget(self.details)
        self.tabs.addTab(review, "Sources and admission")
        report = QWidget()
        box = QVBoxLayout(report)
        bar = QHBoxLayout()
        self.group = QComboBox()
        self.which = QComboBox()
        self.which.addItems(
            [
                "Summary",
                "Coverage",
                "Sessions",
                "Pairs",
                "Influence",
                "Exclusions",
                "Pareto",
            ]
        )
        self.scope = QComboBox()
        self.scope.addItems(["Joint S and N", "All scopes"])
        for widget in (self.group, self.which, self.scope):
            bar.addWidget(widget)
            widget.currentIndexChanged.connect(self.render_table)
        box.addLayout(bar)
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        box.addWidget(self.table)
        self.tabs.addTab(report, "Tables")
        self.chart = Plot()
        self.tabs.addTab(self.chart, "Session curves and signs")
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        self.s.textChanged.connect(self.debounce)
        self.n.textChanged.connect(self.debounce)
        self.grid.textChanged.connect(self.invalidate)
        self.inputs.itemChanged.connect(self.invalidate)
        self.inputs.itemSelectionChanged.connect(self.show_info)
        self.tabs.currentChanged.connect(self.draw)
        self.invalidate()

    def invalidate(self) -> None:
        self.cohort = None
        self.tables = {}
        self.timer.stop()
        self.tabs.setTabEnabled(1, False)
        self.tabs.setTabEnabled(2, False)
        if self.records:
            self.message.setText(
                "Plan changed. Review results to validate the selection."
            )

    def show_info(self) -> None:
        i = self.inputs.currentRow()
        self.details.setPlainText(
            json.dumps(self.records[i], ensure_ascii=False, indent=2)
            if 0 <= i < len(self.records)
            else ""
        )

    def set_plan(self, plan: dict) -> None:
        self.invalidate()
        self.records = plan["records"]
        self.grid.setText(", ".join(map(str, plan["percentages"])))
        self.s.setText(str(plan.get("sharpness_band", 0)))
        self.n.setText(str(plan.get("noise_band", 0)))
        self.inputs.setRowCount(0)
        self.inputs.setRowCount(len(self.records))
        for i, row in enumerate(self.records):
            for j, key in enumerate(FIELDS):
                if key == "review":
                    box = QComboBox()
                    box.addItems(
                        ["pending", "include", "exclude"]
                        if row.get("source")
                        else ["missing"]
                    )
                    box.setCurrentText(row.get(key, "pending"))
                    box.currentIndexChanged.connect(self.invalidate)
                    self.inputs.setCellWidget(i, j, box)
                    continue
                value = display(row.get(key, ""))
                item = QTableWidgetItem(value)
                if key not in ("event", "date", "stratum", "note"):
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip(value)
                self.inputs.setItem(i, j, item)
        self.inputs.resizeColumnsToContents()
        for i in range(len(FIELDS)):
            self.inputs.setColumnWidth(
                i, max(105, min(240, self.inputs.columnWidth(i) + 12))
            )
        self.inputs.selectRow(0)
        self.tabs.setCurrentIndex(0)
        self.message.setText(
            f"{len(self.records)} source rows. Select a row to inspect metadata and review flags."
        )

    def current(self) -> dict:
        records = []
        for i, original in enumerate(self.records):
            row = dict(original)
            for key in ("event", "date", "stratum", "note", "review"):
                j = FIELDS.index(key)
                row[key] = (
                    self.inputs.cellWidget(i, j).currentText()
                    if key == "review"
                    else self.inputs.item(i, j).text().strip()
                )
            records.append(row)
        return dict(
            version=1,
            records=records,
            percentages=[float(p) for p in self.grid.text().split(",")],
            sharpness_band=float(self.s.text()),
            noise_band=float(self.n.text()),
        )

    def start(self, task: Callable, done: Callable) -> None:
        if self.job:
            return
        self.timer.stop()
        self.job = Work(task)
        self.setEnabled(False)
        self.busy.emit(True)
        self.message.setText("Checking saved evidence…")

        def finish():
            job = self.job
            self.job = None
            self.setEnabled(True)
            self.busy.emit(False)
            if job.error:
                self.message.setText(job.error)
            else:
                try:
                    done(job.result)
                except (KeyError, ValueError, TypeError, AttributeError) as exc:
                    self.message.setText(f"Invalid plan: {exc}")
            job.deleteLater()

        self.job.finished.connect(finish, Qt.ConnectionType.QueuedConnection)
        self.job.start()

    def add(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add saved results", "", "Evidence (run.json manifest.json)"
        )
        if not files:
            return
        try:
            existing = self.current()
        except ValueError as exc:
            self.message.setText(str(exc))
            return

        def append(plan):
            if existing["records"]:
                existing["records"].extend(plan["records"])
                plan = existing
            self.set_plan(plan)

        self.start(lambda: draft([Path(f) for f in files]), append)

    def missing(self) -> None:
        target, ok = QInputDialog.getItem(
            self, "Missing event", "Object", ["jupiter", "saturn", "moon"], 0, False
        )
        if not ok:
            return
        try:
            plan = self.current()
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        plan["records"].append(dict(target=target, stratum="default", review="missing"))
        self.set_plan(plan)
        self.inputs.selectRow(len(self.records) - 1)

    def open_plan(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open H3 plan", "", "Plan (*.json)")
        if path:
            self.start(lambda: load(Path(path)), self.set_plan)

    def save(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save new plan", "h3.json", "Plan (*.json)"
        )
        if not path:
            return
        try:
            plan = self.current()
            check_destination(plan, Path(path).parent)
            data = json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False)
            with Path(path).open("x", encoding="utf-8") as file:
                file.write(data)
            self.message.setText(f"Saved {path}")
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc))

    def calculate(self) -> None:
        self.invalidate()
        try:
            self.plan = self.current()
        except ValueError as exc:
            self.message.setText(str(exc))
            return

        def ready(cohort):
            self.cohort = cohort
            self.group.clear()
            for group in sorted(cohort.groups):
                self.group.addItem(" / ".join(group), group)
            self.refresh()
            if self.tables:
                self.tabs.setCurrentIndex(1)

        self.start(lambda: prepare(self.plan), ready)

    def debounce(self) -> None:
        if self.cohort:
            self.timer.start(250)

    def refresh(self) -> None:
        if not self.cohort:
            return
        try:
            self.plan = self.current()
            primary, trial = compute(self.cohort, self.plan)
        except (ValueError, ArithmeticError) as exc:
            self.tables = {}
            self.message.setText(str(exc))
            self.table.setRowCount(0)
            self.chart.scene().clear()
            return
        self.tables = trial or primary
        label = (
            "Sensitivity preview · primary tables preserved in export"
            if trial
            else "Primary results · exact zero"
        )
        self.message.setText(
            f"{label} · {len(self.tables['exclusions'])} exclusions or issues. Two events are preliminary. Check Coverage before interpretation."
        )
        self.tabs.setTabEnabled(1, True)
        self.tabs.setTabEnabled(2, True)
        self.render_table()
        self.draw()

    def render_table(self) -> None:
        group = self.group.currentData()
        if not self.tables or not group:
            return
        name = self.which.currentText().lower()
        rows = [
            r
            for r in self.tables[name]
            if (name == "exclusions" or (r["target"], r["stratum"]) == tuple(group))
            and (self.scope.currentIndex() or r.get("scope", "joint") == "joint")
        ]
        fields = list(rows[0]) if rows else []
        self.table.clear()
        self.table.setColumnCount(len(fields))
        self.table.setHorizontalHeaderLabels(
            [k.replace("_", " ").title() for k in fields]
        )
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, key in enumerate(fields):
                value = display(row[key])
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                self.table.setItem(i, j, cell)
        self.table.resizeColumnsToContents()
        for j in range(len(fields)):
            self.table.setColumnWidth(j, min(300, self.table.columnWidth(j) + 18))

    def draw(self) -> None:
        if not self.tables or self.tabs.currentIndex() != 2:
            return
        data = BytesIO()
        figure(self.tables, *self.group.currentData()).savefig(
            data, format="png", dpi=130
        )
        pix = QPixmap()
        pix.loadFromData(data.getvalue())
        scene = self.chart.scene()
        scene.clear()
        scene.addPixmap(pix)
        scene.setSceneRect(scene.itemsBoundingRect())
        self.chart.fit()

    def bundle(self) -> None:

        if not self.cohort or not self.tables:
            self.message.setText("Review results first.")
            return
        root = QFileDialog.getExistingDirectory(self, "New report under…")
        if root:
            try:
                plan = self.current()
            except ValueError as exc:
                self.message.setText(str(exc))
                return
            self.start(
                lambda: publish_tables(plan, Path(root)),
                lambda p: self.message.setText(f"Exported {p}"),
            )

    def publish(self) -> None:
        root = QFileDialog.getExistingDirectory(self, "New report under…")
        if not root:
            return
        try:
            plan = self.current()
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        self.start(
            lambda: export(plan, Path(root)),
            lambda p: self.message.setText(f"Exported {p}"),
        )


def publish_tables(plan: dict, root: Path) -> Path:
    from ..reporting.bundle import bundle

    cohort = prepare(plan)
    check_destination(plan, root.resolve())
    primary, trial = compute(cohort, plan)
    sheets = {"H3 " + k: rows for k, rows in primary.items()}
    if trial:
        sheets["Sensitivity"] = [
            dict(table=k, **r) for k, rows in trial.items() for r in rows
        ]
    saved = dict(run_id="H3.v1", plan=plan, primary=primary, sensitivity=trial)
    groups = sorted(cohort.groups)
    return bundle(
        Path(root),
        saved,
        h3=sheets,
        charts=(figure(primary, *g) for g in groups),
    )
