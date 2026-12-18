"""Interactive read-only comparison of A24 decisions."""

from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..analysis.recommendations import (
    DEFAULT,
    SENSITIVITY,
    Candidates,
    Point,
    Strategy,
    recommend,
)
from ..reporting.recommendations import export, report
from ..storage.tiff import decode_tiff
from .preview import Camera, Preview


def names(points: Iterable[Point]) -> str:
    return ", ".join(f"{p.stack} ({p.percentage}%)" for p in points)


def label() -> QLabel:
    widget = QLabel()
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


class Comparison(QDialog):
    def __init__(
        self, parent: QWidget, group: Candidates, first: int, second: int
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Compare verified TIFFs")
        self.resize(960, 600)
        self.points = group.points
        self.camera = Camera()
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Shared scale and gain · Scroll to zoom · Right-drag to pan · Locate missing TIFFs by SHA-256"
            )
        )
        row = QHBoxLayout()
        layout.addLayout(row)
        self.views = [Preview(self.camera), Preview(self.camera)]
        self.boxes = []
        for i, index in enumerate((first, second)):
            column = QVBoxLayout()
            row.addLayout(column)
            box = QComboBox()
            self.boxes.append(box)
            box.addItems([names([p]) for p in self.points])
            box.setCurrentIndex(index)
            column.addWidget(box)
            column.addWidget(self.views[i])
            self.views[i].changed.connect(self.views[1 - i].update)
            locate = QPushButton("Locate TIFF…")
            column.addWidget(locate)
            locate.clicked.connect(lambda _, side=i: self.locate(side))
            box.currentIndexChanged.connect(lambda _, side=i: self.load(side))
            self.load(i)

    def locate(self, side: int) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select matching stack", "", "TIFF (*.tif *.tiff)"
        )
        if path:
            self.load(side, Path(path))

    def load(self, side: int, path: Path | None = None) -> None:
        point = self.points[self.boxes[side].currentIndex()]
        path = path or point.path
        view = self.views[side]
        if not path or not point.digest:
            view.display(None, "Locate the original TIFF to compare.")
            return
        try:
            pixels = decode_tiff(path, expected_sha256=point.digest)
        except (ValueError, OSError) as error:
            view.display(None, str(error))
            return
        if all(v.pixels is None for v in self.views):
            h, w = pixels.shape[:2]
            self.camera.center = QPointF(w / 2, h / 2)
            self.camera.zoom = min(1, 420 / w, 440 / h)
        view.display(pixels)


class Recommendations(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.groups: list[Candidates] = []
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.recording = QComboBox()
        self.recording.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        controls.addWidget(self.recording, 1)
        self.strategy = QComboBox()
        for rule in Strategy:
            self.strategy.addItem(rule.value.replace("-", " ").capitalize(), rule.value)
        controls.addWidget(self.strategy)
        controls.addWidget(QLabel("Allowed S loss"))
        self.limit = QDoubleSpinBox()
        self.limit.setRange(0, 100)
        self.limit.setSuffix("%")
        self.limit.setValue(DEFAULT)
        controls.addWidget(self.limit)
        self.save = QPushButton("Export all…")
        self.save.clicked.connect(self.write)
        controls.addWidget(self.save)
        self.summary = label()
        layout.addWidget(self.summary)
        self.body = QWidget()
        layout.addWidget(self.body, 1)
        row = QHBoxLayout(self.body)
        row.setContentsMargins(0, 0, 0, 0)
        self.chart = QVBoxLayout()
        self.canvas = None
        row.addLayout(self.chart, 1)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "Stack",
                "Keep %",
                "Status",
                "S (code²/px²)",
                "N (code)",
                "S loss %",
                "ΔN (code)",
            ]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        row.addWidget(self.table, 2)
        self.sensitivity = label()
        layout.addWidget(self.sensitivity)
        self.compare = QPushButton("Compare recommendation with highlighted row…")
        self.compare.clicked.connect(self.show_pair)
        layout.addWidget(self.compare)
        self.message = label()
        layout.addWidget(self.message)
        self.recording.currentIndexChanged.connect(self.refresh)
        self.strategy.currentIndexChanged.connect(self.refresh)
        self.limit.valueChanged.connect(self.refresh)

    def populate(self, groups: list[Candidates]) -> None:
        self.groups = groups
        self.recording.blockSignals(True)
        self.recording.clear()
        for g in groups:
            key = g.recording
            self.recording.addItem(
                f"{key.object_id} / {key.session_id} / {key.recording_id} · {g.role}"
            )
        self.recording.blockSignals(False)
        self.save.setEnabled(bool(groups))
        self.refresh()

    def rule(self) -> Strategy:
        return Strategy(self.strategy.currentData())

    def refresh(self) -> None:
        self.message.clear()
        self.sensitivity.clear()
        self.table.setRowCount(0)
        self.body.hide()
        self.compare.setEnabled(False)
        self.limit.setEnabled(self.rule() == Strategy.BALANCED)
        if self.recording.currentIndex() < 0:
            self.summary.setText("No recording results available.")
            return
        group = self.groups[self.recording.currentIndex()]
        choice = recommend(group, self.rule(), self.limit.value())
        if not choice.winners:
            self.summary.setText(choice.reason)
            return
        self.body.show()
        self.compare.setEnabled(len(group.points) > 1)
        self.first = group.points.index(choice.winners[0])
        self.summary.setText(
            f"Recommended · {names(choice.winners)} — {choice.reason}.\n"
            f"Loss and ΔN relative to {choice.baseline.stack}. S measures gradient strength, N is a noise proxy."
        )
        self.sensitivity.setText(
            "Balanced   "
            + "    |    ".join(
                f"{t}% → {names(recommend(group, tolerance=t).winners)}"
                for t in SENSITIVITY
            )
        )
        self.table.setRowCount(len(group.points))
        for i, p in enumerate(group.points):
            loss, delta = choice.tradeoff(p)
            status = (
                "Recommended"
                if p in choice.winners
                else "Front"
                if p.front
                else "Dominated"
            )
            for j, value in enumerate(
                (p.stack, p.percentage, status, p.sharpness, p.noise, loss, delta)
            ):
                item = QTableWidgetItem(
                    "—"
                    if value is None
                    else f"{value:.7g}"
                    if isinstance(value, float)
                    else str(value)
                )
                item.setToolTip(str(value) if value is not None else "Zero baseline")
                font = self.table.font()
                font.setBold(p in choice.winners)
                item.setFont(font)
                self.table.setItem(i, j, item)
        self.table.resizeColumnsToContents()
        # Some Windows styles size the delegate using the regular font even
        # for bold items. Reserve space for both cell margins and focus borders.
        padding = max(16, self.table.fontMetrics().height())
        for column in range(self.table.columnCount()):
            items = (
                self.table.item(row, column) for row in range(self.table.rowCount())
            )
            width = max(
                QFontMetrics(item.font()).horizontalAdvance(item.text())
                for item in items
            )
            self.table.setColumnWidth(
                column, max(self.table.columnWidth(column), width + padding)
            )
        other = group.points.index(choice.baseline)
        if other == self.first:
            other = next(
                (i for i, p in enumerate(group.points) if i != self.first and p.front),
                (self.first + 1) % len(group.points),
            )
        self.table.selectRow(other)
        if self.canvas is None:
            from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
            from matplotlib.figure import Figure

            self.canvas = FigureCanvasQTAgg(
                Figure(figsize=(3, 2.4), layout="constrained")
            )
            self.chart.addWidget(self.canvas)
        self.canvas.figure.clear()
        ax = self.canvas.figure.subplots()
        for p in group.points:
            chosen = p in choice.winners
            ax.scatter(
                p.sharpness,
                p.noise,
                color="#bc4200" if chosen else "#186893" if p.front else "#999999",
                marker="*" if chosen else "o" if p.front else "x",
                s=135 if chosen else 30,
                zorder=3 if chosen else 2,
            )
        ax.set(
            xlabel="S (code²/px²)",
            ylabel="N (code)",
            title="★ Recommended   ● Front   × Dominated",
        )
        ax.title.set_fontsize(9)
        ax.tick_params(labelsize=8)
        ax.margins(0.13)
        self.canvas.draw_idle()

    def show_pair(self) -> None:
        group = self.groups[self.recording.currentIndex()]
        dialog = Comparison(self, group, self.first, max(0, self.table.currentRow()))
        dialog.exec()
        dialog.deleteLater()

    def write(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export decisions outside the source folder",
            "recommendations.csv",
            "CSV (*.csv)",
        )
        if path:
            try:
                export(Path(path), report(self.groups, self.rule(), self.limit.value()))
                self.message.setText(f"Saved {path}")
            except (OSError, ValueError) as error:
                self.message.setText(str(error))
