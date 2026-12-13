import json
import os
import weakref

import numpy as np
import pytest
from test_workflow import registry_fixture

from astronomical_frame_selection.domain import Region, RegionPurpose
from astronomical_frame_selection.storage.tiff import decode_tiff

pytestmark = pytest.mark.gui
pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from astronomical_frame_selection.gui import window  # noqa: E402


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "QT_QPA_PLATFORM", os.environ.get("QT_QPA_PLATFORM", "offscreen")
    )
    app = QApplication.instance() or QApplication([])
    w = window.ReviewWindow()
    w.show()
    w.open_registry(registry_fixture(tmp_path))
    app.processEvents()
    yield w
    w.dirty = False
    w.close()
    app.processEvents()


def select(w, index):
    w.tree.setCurrentItem(w.tree.topLevelItem(0).child(0).child(index))
    QApplication.processEvents()


def test_only_active_images_and_shared_gain(desktop, monkeypatch):
    w = desktop
    calls = []

    def track(path, **kwargs):
        calls.append(path.name)
        return decode_tiff(path, **kwargs)

    monkeypatch.setattr(window, "decode_tiff", track)
    select(w, 2)
    assert calls == ["first-100.tif"]
    left, right = w.panes
    assert right.pixels is None
    w.compare.click()
    assert calls == ["first-100.tif", "first-25.tif"]
    original = [p.pixels.copy() for p in w.panes]
    w.gain.setValue(8)
    for pane, samples in zip(w.panes, original, strict=True):
        assert pane.image.pixelColor(0, 0).red() == round(
            int(samples[0, 0, 0]) * 8 / 257
        )
        np.testing.assert_array_equal(pane.pixels, samples)
        assert not pane.pixels.flags.writeable
    assert len(calls) == 2
    inactive = weakref.ref(right.pixels)
    w.compare.click()
    assert inactive() is None and right.image.isNull()
    previous = weakref.ref(left.pixels)
    w.tree.setCurrentItem(w.tree.currentItem().child(0))
    assert previous() is None and calls[-1] == "first-25.tif"
    np.testing.assert_array_equal(decode_tiff(w.record.stacks[0].path), original[1])


def test_linked_source_rectangle_and_explicit_review(desktop, monkeypatch):
    w = desktop
    select(w, 2)
    w.compare.click()
    QApplication.processEvents()
    left, right = w.panes
    w.fit()
    old = w.camera.zoom
    event = QWheelEvent(
        QPointF(),
        QPointF(),
        QPoint(),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    QApplication.sendEvent(right, event)
    assert w.camera.zoom == pytest.approx(old / 1.25)
    center = left.rect().center()
    QTest.mousePress(left, Qt.MouseButton.RightButton, pos=center)
    QTest.mouseMove(left, center + QPoint(10, 8))
    QTest.mouseRelease(left, Qt.MouseButton.RightButton, pos=center + QPoint(10, 8))
    assert w.camera.center.x() == pytest.approx(2 - 10 / w.camera.zoom)
    for pane in w.panes:
        pt = pane.transform().map(QPointF(2, 1))
        assert pt == QPointF(pane.width() / 2 + 10, pane.height() / 2 + 8)
    start = right.transform().map(QPointF(3, 2)).toPoint()
    finish = right.transform().map(QPointF(1, 1)).toPoint()
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes
    )
    QTest.mousePress(right, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(right, finish)
    QTest.mouseRelease(right, Qt.MouseButton.LeftButton, pos=finish)
    w.editor.purpose.setCurrentIndex(2)
    expected = Region("roi-1", RegionPurpose.BACKGROUND_NOISE, 1, 1, 2, 1)
    assert left.regions[-1] == right.regions[-1] == expected
    assert w.dirty
    w.compare.click()
    w.save_button.click()
    assert not w.dirty and not w.check.verified
    assert w.check.roi.regions[-1] == expected
    assert w.check.roi.basis_stack_id == "25"
    QApplication.processEvents()
    assert not w.verify_button.isEnabled()
    w.choices[0].setCurrentIndex(0)
    QApplication.processEvents()
    assert left.regions[-1] == expected and w.verify_button.isEnabled()
    w.editor.fields[0].setValue(0)
    assert not w.verify_button.isEnabled()
    QApplication.processEvents()
    w.choices[0].setCurrentIndex(1)
    QApplication.processEvents()
    assert w.verify_button.isEnabled()
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No
    )
    w.verify_button.click()
    assert not w.check.verified
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes
    )
    w.verify_button.click()
    w.open_registry(w.registry.path)
    select(w, 2)
    assert w.check.verified and w.check.roi.regions[0].x == 0


def test_cancel_navigation_and_recover_from_bad_preview(desktop, monkeypatch):
    w = desktop
    w.editor.remove()
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Cancel
    )
    select(w, 1)
    assert w.dirty and w.record.id.recording_id == "absent"
    assert not w.close()
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Discard
    )
    select(w, 1)
    assert w.panes[0].pixels is None and not w.verify_button.isEnabled()
    w.choices[0].setCurrentIndex(0)
    assert w.panes[0].pixels is not None
    assert not w.verify_button.isEnabled()


def test_new_roi_pending_and_failed_save_retains_edits(desktop, monkeypatch):
    w = desktop
    path = w.registry.path
    doc = json.loads(path.read_bytes())
    del doc["objects"][0]["sessions"][0]["recordings"][0]["roi"]
    path.write_text(json.dumps(doc))
    w.open_registry(path)
    assert "missing_roi" in w.findings.toPlainText()
    assert not w.save_button.isEnabled()
    w.editor.add(0, 0, 1, 1)
    w.editor.remove()
    assert not w.dirty and not w.save_button.isEnabled()
    w.editor.add(0, 0, 1, 1)
    w.editor.purpose.setCurrentIndex(1)
    w.save_button.click()
    assert not w.check.verified and w.check.roi.basis_stack_id == "25"
    assert w.check.roi.regions[0].purpose == RegionPurpose.ON_OBJECT_NOISE
    w.editor.fields[2].setValue(5)
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a[-1]))
    before = path.read_bytes()
    w.save_button.click()
    assert warnings and w.dirty and path.read_bytes() == before


def test_review_requires_painted_regions_after_edit(desktop):
    w = desktop
    select(w, 2)
    w.editor.fields[0].setValue(0)
    assert not w.seen
    w.choices[0].setCurrentIndex(0)
    w.choices[0].setCurrentIndex(1)
    QApplication.processEvents()
    assert set(w.seen) == {"100"}
    w.camera.center = QPointF(100, 100)
    w.choices[0].setCurrentIndex(0)
    QApplication.processEvents()
    assert set(w.seen) == {"100"} and not w.verify_button.isEnabled()
    w.camera.center = QPointF(3.9, 1)
    w.redraw()
    QApplication.processEvents()
    assert not w.verify_button.isEnabled()
    w.fit()
    QApplication.processEvents()
    assert w.verify_button.isEnabled()
    w.basis.setCurrentIndex(0)
    assert not w.seen and not w.verify_button.isEnabled()


def test_draw_basis_and_zoom_during_drag(desktop, monkeypatch):
    w = desktop
    select(w, 2)
    while w.editor.regions:
        w.editor.remove()
    w.choices[0].setCurrentIndex(0)
    p = w.panes[0]
    w.camera.zoom = 40
    start = p.transform().map(QPointF(0, 0)).toPoint()
    QTest.mousePress(p, Qt.MouseButton.LeftButton, pos=start)
    QApplication.sendEvent(
        p,
        QWheelEvent(
            QPointF(),
            QPointF(),
            QPoint(),
            QPoint(0, 480),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.ScrollUpdate,
            False,
        ),
    )
    assert w.camera.zoom > 80
    end = p.transform().map(QPointF(3, 2)).toPoint()
    QTest.mouseMove(p, end)
    QTest.mouseRelease(p, Qt.MouseButton.LeftButton, pos=end)
    w.save_button.click()
    assert w.check.roi.basis_stack_id == "25"
    assert w.check.roi.regions == (Region("roi-1", RegionPurpose.DETAIL, 0, 0, 3, 2),)
    w.choices[0].setCurrentIndex(1)
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Cancel
    )
    p.rectangle.emit(0, 0, 1, 1)
    assert not w.dirty and len(w.editor.regions) == 1 and w.basis.currentIndex() == 0


def test_clear_last_region_requires_confirmation_and_preserves_siblings(
    desktop, monkeypatch
):
    w = desktop
    select(w, 2)
    path = w.registry.path
    before = path.read_bytes()
    while w.editor.regions:
        w.editor.remove()
    assert not w.verify_button.isEnabled() and w.save_button.isEnabled()
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Cancel
    )
    w.save_button.click()
    assert path.read_bytes() == before and w.dirty
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes
    )
    w.save_button.click()
    expected = json.loads(before)
    expected["objects"][0]["sessions"][0]["recordings"][2]["roi"] = None
    assert json.loads(path.read_bytes()) == expected
    assert not w.dirty and not w.check.verified and w.record.roi is None


def test_single_preview_reclaims_comparison_space(desktop):
    w = desktop
    single = w.panes[0].width()
    w.compare.click()
    QApplication.processEvents()
    assert single > 1.8 * w.panes[0].width()
    w.compare.click()
    QApplication.processEvents()
    assert w.panes[0].width() == single and w.panes[1].pixels is None
