"""Recording-local rectangle editor."""

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QSpinBox,
    QWidget,
)

from ..domain import Region, RegionPurpose


class Editor(QWidget):
    edited = Signal()
    highlight = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.regions: list[Region] = []
        self.rows = QListWidget()
        self.rows.setMinimumHeight(65)
        self.rows.setMaximumHeight(150)
        self.purpose = QComboBox()
        for value in RegionPurpose:
            self.purpose.addItem(value.value.replace("_", " ").capitalize())
        self.fields = []
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.rows, 0, 0, 1, 2)
        layout.addWidget(self.purpose, 1, 0, 1, 2)
        for i, label in enumerate(("X", "Y", "Width", "Height")):
            spin = QSpinBox()
            spin.setRange(int(i >= 2), 2147483647)
            spin.setPrefix(label + "  ")
            spin.setKeyboardTracking(False)
            layout.addWidget(spin, 2 + i // 2, i % 2)
            self.fields.append(spin)
            spin.valueChanged.connect(self.edit)
        remove = QPushButton("Remove selected")
        remove.clicked.connect(self.remove)
        layout.addWidget(remove, 4, 0, 1, 2)
        hint = QLabel(
            "Left drag adds a region. Select a row to change its purpose or coordinates."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint, 5, 0, 1, 2)
        self.rows.currentRowChanged.connect(self.select)
        self.purpose.currentIndexChanged.connect(self.edit)
        self.reset([])

    def label(self, r: Region) -> str:
        return f"{r.region_id}  ·  {r.purpose.value.replace('_', ' ')}"

    def reset(self, regions: list[Region]) -> None:
        self.rows.clear()
        self.regions = regions
        self.rows.addItems([self.label(r) for r in regions])
        self.rows.setCurrentRow(0 if regions else -1)
        if not regions:
            self.select(-1)

    def select(self, index: int) -> None:
        for control in [self.purpose, *self.fields]:
            control.setEnabled(index >= 0)
        if index >= 0:
            r = self.regions[index]
            with QSignalBlocker(self.purpose):
                self.purpose.setCurrentIndex(list(RegionPurpose).index(r.purpose))
            for spin, value in zip(
                self.fields, (r.x, r.y, r.width, r.height), strict=True
            ):
                with QSignalBlocker(spin):
                    spin.setValue(value)
        self.highlight.emit()

    def edit(self) -> None:
        index = self.rows.currentRow()
        if index >= 0:
            region = Region(
                self.regions[index].region_id,
                list(RegionPurpose)[self.purpose.currentIndex()],
                *(spin.value() for spin in self.fields),
            )
            self.regions[index] = region
            self.rows.item(index).setText(self.label(region))
            self.edited.emit()

    def add(self, x: int, y: int, width: int, height: int) -> None:
        number = 1
        ids = {r.region_id for r in self.regions}
        while f"roi-{number}" in ids:
            number += 1
        region = Region(f"roi-{number}", RegionPurpose.DETAIL, x, y, width, height)
        self.regions.append(region)
        self.rows.addItem(self.label(region))
        self.rows.setCurrentRow(len(self.regions) - 1)
        self.edited.emit()

    def remove(self) -> None:
        index = self.rows.currentRow()
        if index >= 0:
            self.reset(self.regions[:index] + self.regions[index + 1 :])
            self.edited.emit()
