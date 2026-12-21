"""Source-coordinate rendering for linked stack previews."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QImage,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QRegion,
    QTransform,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from ..domain import Region, RegionPurpose

COLORS = {
    RegionPurpose.DETAIL: "#5fe1ff",
    RegionPurpose.ON_OBJECT_NOISE: "#ffbf58",
    RegionPurpose.BACKGROUND_NOISE: "#ee94ff",
    RegionPurpose.LUNAR_CONTROL: "#80ed99",
}


@dataclass
class Camera:
    center: QPointF = field(default_factory=QPointF)
    zoom: float = 1.0
    gain: float = 1.0


class Preview(QWidget):
    changed = Signal()
    displayed = Signal()
    rectangle = Signal(int, int, int, int)

    def __init__(self, camera: Camera) -> None:
        super().__init__()
        self.camera = camera
        self.pixels: NDArray[np.uint16] | None = None
        self.image = QImage()
        self.regions: list[Region] = []
        self.selected = -1
        self.message = "Open a registry to review stacks"
        self.anchor: QPointF | None = None
        self.pan_start: QPointF | None = None
        self.drag = QRectF()
        self.setMinimumSize(140, 180)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def display(self, pixels: NDArray[np.uint16] | None, message: str = "") -> None:
        self.anchor = self.pan_start = None
        self.drag = QRectF()
        self.pixels = pixels
        self.message = message
        self.render_image()

    def render_image(self) -> None:
        self.image = QImage()
        if self.pixels is not None:
            lut = (
                np.minimum(np.arange(65536) * (self.camera.gain / 257), 255)
                .round()
                .astype(np.uint8)
            )
            rgb = np.ascontiguousarray(lut[self.pixels])
            height, width, _ = rgb.shape
            self.image = QImage(
                rgb.data, width, height, rgb.strides[0], QImage.Format.Format_RGB888
            ).copy()
        self.update()

    def transform(self) -> QTransform:
        scale = self.camera.zoom
        return (
            QTransform()
            .translate(self.width() / 2, self.height() / 2)
            .scale(scale, scale)
            .translate(-self.camera.center.x(), -self.camera.center.y())
        )

    def source(self, point: QPointF) -> QPointF:
        p = self.transform().inverted()[0].map(point)
        return QPointF(
            max(0, min(self.image.width(), round(p.x()))),
            max(0, min(self.image.height(), round(p.y()))),
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101620"))
        if self.image.isNull():
            painter.setPen(QColor("#c1cfdf"))
            painter.drawText(
                self.rect().adjusted(12, 12, -12, -12),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self.message,
            )
            return
        painter.setTransform(self.transform())
        painter.drawImage(QPointF(), self.image)
        for i, r in enumerate(self.regions):
            pen = QPen(QColor(COLORS[r.purpose]), 3 if i == self.selected else 1)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawRect(QRectF(r.x, r.y, r.width, r.height))
        if not self.drag.isEmpty():
            painter.setPen(QPen(Qt.GlobalColor.white, 0, Qt.PenStyle.DashLine))
            painter.drawRect(self.drag)
        painter.end()
        if self.isVisible() and not self.window().isMinimized() and self.regions:
            visible = event.region().intersected(self.visibleRegion())
            transform = self.transform()
            # Only credit a paint that showed the current rectangles on the raster.
            for r in self.regions:
                region = QRectF(r.x, r.y, r.width, r.height)
                bounds = transform.mapRect(region).toAlignedRect()
                if (
                    not QRectF(self.image.rect()).contains(region)
                    or not QRegion(bounds).subtracted(visible).isEmpty()
                ):
                    return
            self.displayed.emit()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if not self.image.isNull():
            self.camera.zoom = min(
                256,
                max(0.001, self.camera.zoom * 1.25 ** (event.angleDelta().y() / 120)),
            )
            self.changed.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.image.isNull():
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.anchor = self.source(event.position())
        elif event.button() == Qt.MouseButton.RightButton:
            self.pan_start = event.position()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.pan_start is not None and event.buttons() & Qt.MouseButton.RightButton:
            self.camera.center -= (event.position() - self.pan_start) / self.camera.zoom
            self.pan_start = event.position()
            self.changed.emit()
        elif self.anchor is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.drag = QRectF(self.anchor, self.source(event.position())).normalized()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.pan_start = None
        if self.anchor is not None and event.button() == Qt.MouseButton.LeftButton:
            rect = (
                QRectF(self.anchor, self.source(event.position())).normalized().toRect()
            )
            self.anchor = None
            self.drag = QRectF()
            self.update()
            if not rect.isEmpty():
                self.rectangle.emit(*rect.getRect())
