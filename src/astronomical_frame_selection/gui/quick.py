"""Independent exploratory workspace."""

import json
from dataclasses import asdict
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import QPointF
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..domain import Region, RegionPurpose
from ..quick import Strategy, measure, preview_tiff, select, sources
from .editor import Editor
from .preview import Camera, Preview
from .task import busy


class Quick(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.files = []
        self.rows = []
        self.camera = Camera()
        self.editor = Editor()
        self.target = QComboBox()
        self.target.addItems(["jupiter", "saturn", "moon"])
        self.strategy = QComboBox()
        self.strategy.addItems(list(Strategy))
        self.limit = QDoubleSpinBox()
        self.limit.setRange(0, 100)
        self.limit.setValue(5)
        self.limit.setSuffix("%")
        self.review = QCheckBox(
            "I checked every image · same scene, scale, processing, alignment and suitable ROIs"
        )
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.table = QTableWidget()
        self.table.setMaximumHeight(150)
        self.figure = Figure(layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(155)
        self.canvas.hide()
        layout = QVBoxLayout(self)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        buttons.addWidget(self.target)
        for label, action in [
            ("Import TIFFs…", self.choose),
            ("Confirm suggestions", self.confirm),
            ("Fit", self.fit),
            ("Save as project…", self.save),
            ("Open project…", self.open),
            ("Export…", self.export),
        ]:
            button = QPushButton(label)
            button.clicked.connect(action)
            buttons.addWidget(button)
        layout.addWidget(
            QLabel(
                "Exploratory only  ·  Drop 2+ TIFFs together  ·  Wheel zoom / right drag pan / left drag ROI  ·  Leave unknown % blank"
            )
        )
        views = QHBoxLayout()
        layout.addLayout(views, 2)
        self.panes = []
        self.boxes = []
        for i in range(2):
            col = QVBoxLayout()
            views.addLayout(col, 1)
            box = QComboBox()
            box.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            self.boxes.append(box)
            col.addWidget(box)
            pane = Preview(self.camera)
            pane.display(None, "Drop TIFFs here")
            self.panes.append(pane)
            col.addWidget(pane, 1)
            pane.rectangle.connect(self.editor.add)
            pane.changed.connect(self.redraw)
            box.currentIndexChanged.connect(lambda _, j=i: self.show_file(j))
        from .assist import assist

        suggest = QPushButton("Suggest selected ROI…")
        suggest.clicked.connect(
            lambda: assist(self.editor, self.panes[0].pixels, self.target.currentText())
        )
        self.editor.layout().addWidget(suggest, 6, 0, 1, 2)
        views.addWidget(self.editor)
        layout.addWidget(self.table)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        run = QPushButton("Compare")
        run.clicked.connect(self.compare)
        for w in (self.review, self.strategy, self.limit, run):
            controls.addWidget(w)
        layout.addWidget(self.note)
        layout.addWidget(self.canvas, 1)
        self.editor.edited.connect(self.invalidate)
        self.editor.highlight.connect(self.redraw)
        self.target.currentIndexChanged.connect(self.invalidate)
        self.review.toggled.connect(
            lambda checked: None if checked else self.clear_results()
        )
        self.strategy.currentIndexChanged.connect(self.plot)
        self.limit.valueChanged.connect(self.plot)
        self.invalidate()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        self.load(
            [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        )
        event.acceptProposedAction()

    def choose(self) -> None:
        paths = QFileDialog.getOpenFileNames(
            self, "New comparison", "", "TIFF (*.tif *.tiff)"
        )[0]
        if paths:
            self.load(list(map(Path, paths)))

    def load(self, paths: list[Path], project: dict | None = None) -> None:
        try:
            files = busy(self, "Checking TIFFs…", lambda: sources(paths))
            regions = []
            if project:
                if [f.digest for f in files] != project["hashes"] or project[
                    "target"
                ] not in ("jupiter", "saturn", "moon"):
                    raise ValueError("Project target or source checksum mismatch.")
                regions = [
                    Region(**(r | dict(purpose=RegionPurpose(r["purpose"]))))
                    for r in project["regions"]
                ]
                self.target.setCurrentText(project["target"])
            self.files = files
            self.editor.reset(regions)
            self.table.setRowCount(0)
            self.table.setColumnCount(3)
            self.table.setHorizontalHeaderLabels(
                ["Stack", "Suggested %", "Confirmed %"]
            )
            self.table.setRowCount(len(files))
            names = []
            for i, f in enumerate(files):
                names.append(
                    f"{i + 1} · {f.path.name}"
                    + (" · RGB8 preview only" if f.bits == 8 else "")
                )
                for j, v in enumerate([names[-1], str(f.suggestion or "")]):
                    self.cell(i, j, v)
                box = QComboBox()
                box.addItems([""] + list(map(str, range(1, 101))))
                if project:
                    box.setCurrentText(project["labels"][i])
                box.currentIndexChanged.connect(self.invalidate)
                self.table.setCellWidget(i, 2, box)
            self.table.resizeColumnsToContents()
            for i, box in enumerate(self.boxes):
                box.clear()
                box.addItems(names)
                box.setCurrentIndex(i)
            self.fit()
            self.invalidate()
        except (ValueError, OSError, KeyError, IndexError, TypeError) as exc:
            QMessageBox.warning(self, "Comparison unavailable", str(exc))

    def cell(self, i: int, j: int, v: str) -> None:
        from PySide6.QtCore import Qt

        item = QTableWidgetItem(v)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.table.setItem(i, j, item)

    def confirm(self) -> None:
        for i, f in enumerate(self.files):
            if f.suggestion:
                self.table.cellWidget(i, 2).setCurrentText(str(f.suggestion))

    def show_file(self, i: int) -> None:
        idx = self.boxes[i].currentIndex()
        if idx >= 0:
            f = self.files[idx]
            try:
                self.panes[i].display(preview_tiff(f.path, expected_sha256=f.digest))
            except (OSError, ValueError) as exc:
                self.panes[i].display(None, str(exc))
                self.invalidate()

    def fit(self) -> None:
        p = self.panes[0]
        if p.pixels is not None:
            h, w = p.pixels.shape[:2]
            self.camera.center = QPointF(w / 2, h / 2)
            self.camera.zoom = 0.95 * min(p.width() / w, p.height() / h)
            self.redraw()

    def redraw(self) -> None:
        for p in self.panes:
            p.regions = self.editor.regions
            p.selected = self.editor.rows.currentRow()
            p.update()

    def invalidate(self) -> None:
        self.review.setChecked(False)
        self.clear_results()
        self.redraw()

    def clear_results(self) -> None:
        self.rows = []
        self.canvas.hide()
        self.table.setColumnCount(3)
        from ..analysis.contrast import SIZES

        w, h = SIZES[self.target.currentText()]
        n = 16 if w == 32 else 8
        self.note.setText(
            f"Detail {w} × {h} px · On object noise {n} × {n} px · Review before comparing."
        )

    def labels(self) -> list[str]:
        return [
            self.table.cellWidget(i, 2).currentText() for i in range(len(self.files))
        ]

    def compare(self) -> None:
        self.clear_results()
        try:
            if not self.files or not self.review.isChecked():
                raise ValueError("Import files and confirm the visual checks first.")
            args = (
                self.files,
                self.target.currentText(),
                self.editor.regions.copy(),
                self.labels(),
            )
            self.rows = busy(
                self, "Comparing original samples…", lambda: measure(*args)
            )
            self.plot()
        except (ValueError, OSError) as exc:
            self.note.setText(str(exc))

    def plot(self) -> None:
        if not self.rows:
            return
        self.decision = select(
            self.rows,
            self.target.currentText(),
            Strategy(self.strategy.currentText()),
            self.limit.value(),
        )
        winners = [p.stack for p in self.decision.winners]
        self.note.setText(
            self.decision.reason + " · Selected IDs: " + (", ".join(winners) or "none")
        )
        keys = list(self.rows[0])[4:]
        self.table.setColumnCount(3 + len(keys))
        self.table.setHorizontalHeaderLabels(
            ["Stack", "Suggested %", "Confirmed %", *keys]
        )
        self.figure.clear()
        ax, c = self.figure.subplots(1, 2)
        for i, r in enumerate(self.rows):
            for j, k in enumerate(keys, 3):
                self.cell(i, j, str(r[k]))
            color = "#008572" if r.get("front") else "#687589"
            ax.scatter(
                r["N"],
                r["S"],
                color=color,
                marker="*" if r["id"] in winners else "o",
                s=75,
            )
            ax.annotate(
                r["id"], (r["N"], r["S"]), xytext=(4, 2), textcoords="offset points"
            )
            c.bar(r["id"], r["C"], color=color)
        ax.set(xlabel="N (code)", ylabel="S (code²/px²)")
        c.set(xlabel="Stack ID", ylabel="C (ratio)")
        self.canvas.show()
        self.canvas.draw_idle()

    def document(self) -> dict:
        return dict(
            mode="exploratory-v1",
            target=self.target.currentText(),
            paths=[str(f.path) for f in self.files],
            hashes=[f.digest for f in self.files],
            labels=self.labels(),
            regions=[asdict(r) for r in self.editor.regions],
        )

    def save(self) -> None:
        if self.files:
            path = QFileDialog.getSaveFileName(
                self, "New exploratory project", "", "JSON (*.json)"
            )[0]
            if path:
                try:
                    with Path(path).open("x", encoding="utf8") as stream:
                        json.dump(self.document(), stream, indent=2)
                except OSError as exc:
                    QMessageBox.warning(self, "Save failed", str(exc))

    def open(self) -> None:
        path = QFileDialog.getOpenFileName(
            self, "Open exploratory project", "", "JSON (*.json)"
        )[0]
        if path:
            try:
                doc = json.loads(Path(path).read_text(encoding="utf8"))
                if doc["mode"] != "exploratory-v1" or len(doc["paths"]) != len(
                    doc["labels"]
                ):
                    raise ValueError("Invalid exploratory project.")
                self.load(list(map(Path, doc["paths"])), doc)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                QMessageBox.warning(self, "Open failed", str(exc))

    def export(self) -> None:
        if not self.rows:
            self.note.setText("Compare first.")
            return
        path = QFileDialog.getExistingDirectory(self, "Parent folder")
        if path:
            try:
                from tempfile import mkdtemp

                out = Path(mkdtemp(prefix="quick-", dir=path))
                doc = self.document() | dict(
                    rows=self.rows,
                    reason=self.decision.reason,
                    winners=[p.stack for p in self.decision.winners],
                    strategy=self.strategy.currentText(),
                    tolerance=self.limit.value(),
                    units=dict(S="code²/px²", N="code", C="ratio"),
                )
                (out / "results.json").write_text(
                    json.dumps(doc, indent=2), encoding="utf8"
                )
                self.figure.savefig(out / "comparison.svg")
                QMessageBox.information(self, "Exported", str(out))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Export failed", str(exc))
