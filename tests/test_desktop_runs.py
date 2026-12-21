"""Exercise the Qt worker, installed CLI and saved evidence with real synthetic files."""

import json
from pathlib import Path
from threading import Event
from time import monotonic, sleep

import pytest
from test_cli import invoke
from test_workflow import KEYS, PARETO, catalog

from astronomical_frame_selection import runs, workflow

pytestmark = pytest.mark.gui
pytest.importorskip("PySide6")
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402
from test_gui import desktop as desktop  # noqa: E402
from test_gui import select  # noqa: E402


def until(predicate):
    deadline = monotonic() + 45
    while not predicate():
        if monotonic() > deadline:
            pytest.fail("Qt operation timed out")
        QApplication.processEvents()
        sleep(0.005)


@pytest.fixture
def panel(desktop, tmp_path):
    p = desktop.execution
    desktop.tabs.setCurrentWidget(p)
    p.root.setText(str(tmp_path / "runs"))
    yield p
    if p.job is not None:
        p.request_cancel()
        until(lambda: p.job is None)


def test_batch_validation_and_unsaved_guard(desktop, panel, tmp_path):
    desktop.editor.remove()
    assert (
        not panel.validate_button.isEnabled() and not panel.analyze_button.isEnabled()
    )
    desktop.save_button.click()
    panel.scope.setCurrentIndex(1)
    panel.validate_button.click()
    until(lambda: panel.job is None)
    log = panel.log.toPlainText()
    assert panel.status.text() == "Validation complete"
    assert "Inspected 4 recordings" in log and "missing_variant" in log
    assert "pixel_decode_error" not in log and "unverified_roi" in log
    assert "Warning duplicate_content" in log and "Warnings 1" in log
    assert not (tmp_path / "runs").exists() and not panel.view.isEnabled()


@pytest.mark.parametrize("analyze", [True, False])
def test_checkpoint_cancellation_keeps_gui_live(desktop, panel, monkeypatch, analyze):
    entered = Event()
    release = Event()
    heartbeat = []
    select(desktop, 2)
    if analyze:
        original = workflow.decode_tiff

        def block(path, **kwargs):
            if path.name == "first-100.tif":
                entered.set()
                assert release.wait(15)
            return original(path, **kwargs)

        monkeypatch.setattr(workflow, "decode_tiff", block)
    else:
        original = workflow.inspect_recording_inputs

        def block(*args, **kwargs):
            entered.set()
            assert release.wait(15)
            return original(*args, **kwargs)

        monkeypatch.setattr(workflow, "inspect_recording_inputs", block)
    panel.start(analyze)
    job = panel.job
    try:
        until(entered.is_set)
        QTimer.singleShot(0, lambda: heartbeat.append(True))
        until(lambda: heartbeat and "first" in panel.status.text())
        assert not desktop.close()
        assert not desktop.tabs.isTabEnabled(0)
        panel.start(not analyze)
        assert panel.job is job and not panel.analyze_button.isEnabled()
        panel.stop.click()
        QTest.qWait(20)
        assert panel.status.text().startswith("Cancellation requested")
        assert not panel.stop.isEnabled() and job.isRunning()
    finally:
        release.set()
    until(lambda: panel.job is None)
    assert panel.status.text().endswith(" cancelled") and desktop.tabs.isTabEnabled(0)
    if analyze:
        panel.view.click()
        saved = desktop.results.saved
        assert (
            saved["status"] == "cancelled" and saved["stopped_at"]["stage"] == "metric"
        )
        assert (
            len(saved["tables"]["measurements"]) == 2 and not saved["tables"]["objects"]
        )
        assert not desktop.results.copy.isEnabled()
    else:
        assert panel.directory is None and not Path(panel.root.text()).exists()


def test_equivalence_and_reopen_cli_history(desktop, panel, tmp_path, monkeypatch):
    path = desktop.registry.path
    result = invoke(tmp_path, "analyze", "--registry", path, "--all")
    assert result.returncode == 0, result.stderr
    cli_dir = Path(result.stdout.strip())
    cli = runs.read_run(cli_dir)
    panel.scope.setCurrentIndex(1)
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Analysis complete", panel.log.toPlainText()
    panel.view.click()
    browser = desktop.results
    gui = browser.saved
    assert gui["run_id"] != cli["run_id"]
    assert gui["settings"] == cli["settings"] and gui["recordings"] == cli["recordings"]
    for key, rows in cli["tables"].items():
        assert gui["tables"][key] == [dict(row, run_id=gui["run_id"]) for row in rows]
    assert "pixel_decode_error" in browser.summary.toPlainText()
    assert "Warning duplicate_content" in browser.summary.toPlainText()
    assert "Warnings 1" in panel.log.toPlainText()
    path.write_text("{}")
    (tmp_path / "first-25.tif").unlink()
    browser.list_runs(cli_dir.parent)
    assert browser.history.count() == 1
    browser.history.activated.emit(0)
    assert browser.saved == cli and browser.directory == cli_dir
    assert cli["settings"]["registry"]["sha256"] in browser.context.toPlainText()
    browser.names.setCurrentText("Comparisons")
    browser.search.setText("first")
    assert browser.filtered.rowCount() == 4
    assert browser.plot.scene().items()[0].pixmap().width() > 0
    destination = tmp_path / "copies"
    destination.mkdir()
    monkeypatch.setattr(
        QFileDialog, "getExistingDirectory", lambda *a: str(destination)
    )
    for name in ("measurements.csv", "figure-0001.png", "figure-0001.pdf"):
        browser.artifacts.setCurrentText(name)
        browser.copy.click()
        assert (destination / name).read_bytes() == (cli_dir / name).read_bytes()
    (destination / name).write_bytes(b"existing")
    browser.copy.click()
    assert (destination / name).read_bytes() == b"existing"

    def interrupt_copy(source, target):
        target.write(b"partial")
        raise OSError("copy interrupted")

    monkeypatch.setattr(
        "astronomical_frame_selection.gui.results.shutil.copyfileobj", interrupt_copy
    )
    browser.artifacts.setCurrentText("eligibility.csv")
    browser.copy.click()
    assert "copy interrupted" in browser.message.text()
    assert not (destination / "eligibility.csv").exists()
    (cli_dir / "figure-0001.png").unlink()
    browser.open(cli_dir)
    assert browser.saved == cli
    assert "Unavailable" in browser.plot.scene().items()[0].toPlainText()


def test_cross_run_export_copy_and_replaced_files(desktop, tmp_path, monkeypatch):
    a, b = [
        runs.analyze_and_save(
            desktop.registry.path,
            catalog(),
            KEYS,
            recordings=record,
            output_root=tmp_path / "history",
        )
        for record in ("first", "second")
    ]
    browser = desktop.results
    desktop.show_run(a)
    destination = b
    monkeypatch.setattr(
        QFileDialog, "getExistingDirectory", lambda *a: str(destination)
    )
    names = ("measurements.csv", "figure-0001.png", "figure-0001.pdf")
    for name in names:
        (b / name).unlink()
        browser.artifacts.setCurrentText(name)
        browser.copy.click()
        assert "outside a run directory" in browser.message.text()
        assert not (b / name).exists()
        (b / name).write_bytes((a / name).read_bytes())
    browser.open(b)
    assert browser.saved["tables"]["measurements"][0]["recording_id"] == "second"
    assert "checksum mismatch" in browser.plot.scene().items()[0].toPlainText()
    destination = tmp_path / "exports"
    destination.mkdir()
    for name in names:
        browser.artifacts.setCurrentText(name)
        browser.copy.click()
        assert not (destination / name).exists()
        assert "checksum mismatch" in browser.message.text()

    snapshot = runs.read_run(b)
    del snapshot["export_sha256"]
    del snapshot["diagnostics"]["warnings"]
    for entry in snapshot["recordings"]:
        del entry["inspection"]["warnings"]
    (b / "run.json").write_text(json.dumps(snapshot))
    browser.open(b)
    assert "unverified" in browser.title.text()
    browser.artifacts.setCurrentText("measurements.csv")
    browser.copy.click()
    assert "run ID mismatch" in browser.message.text()
    assert not (destination / "measurements.csv").exists()
    browser.artifacts.setCurrentText("comparisons.csv")
    browser.copy.click()
    assert (destination / "comparisons.csv").read_bytes() == (
        b / "comparisons.csv"
    ).read_bytes()


def test_roi_change_resets_completion_but_preserves_history(desktop, panel):
    select(desktop, 2)
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    directory = panel.directory
    assert panel.view.isEnabled() and panel.status.text() == "Analysis complete"
    desktop.editor.fields[0].setValue(0)
    assert not panel.view.isEnabled() and not panel.analyze_button.isEnabled()
    desktop.save_button.click()
    assert not desktop.check.verified and panel.analyze_button.isEnabled()
    assert panel.directory is None and panel.status.text() == "Idle"
    assert panel.bar.value() == 0 and not panel.log.toPlainText()
    desktop.show_run(directory)
    assert desktop.results.saved["recordings"][0]["inspection"]["verified"]


@pytest.mark.parametrize("change", ["recording", "scope", "registry", "output"])
def test_context_change_clears_previous_status(desktop, panel, tmp_path, change):
    panel.validate_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Validation complete"
    if change == "recording":
        select(desktop, 2)
    elif change == "scope":
        panel.scope.setCurrentIndex(1)
    elif change == "registry":
        other = tmp_path / "another.json"
        other.write_bytes(desktop.registry.path.read_bytes())
        desktop.open_registry(other)
    else:
        panel.root.setText(str(tmp_path / "other"))
    assert panel.status.text() == "Idle" and not panel.log.toPlainText()
    assert "complete" not in desktop.statusBar().currentMessage()


def test_empty_registry_all_scope_matches_cli(desktop, panel, tmp_path):
    path = desktop.registry.path
    doc = json.loads(path.read_bytes())
    doc["objects"] = []
    path.write_text(json.dumps(doc))
    desktop.open_registry(path)
    assert (
        not panel.validate_button.isEnabled() and not panel.analyze_button.isEnabled()
    )
    panel.scope.setCurrentIndex(1)
    panel.validate_button.click()
    until(lambda: panel.job is None)
    assert "Inspected 0 recordings" in panel.log.toPlainText()
    assert not Path(panel.root.text()).exists()
    cli = invoke(tmp_path, "validate", "--registry", path, "--all")
    assert cli.returncode == 0 and "recordings=0 findings=0" in cli.stdout
    cli = invoke(tmp_path, "analyze", "--registry", path, "--all")
    assert cli.returncode == 0
    saved = runs.read_run(Path(cli.stdout.strip()))
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    gui = runs.read_run(panel.directory)
    assert gui["status"] == saved["status"] == "complete"
    assert gui["settings"] == saved["settings"] and gui["recordings"] == []
    assert gui["tables"] == saved["tables"] and not any(gui["tables"].values())
    assert len(gui["export_sha256"]) == 6
    panel.scope.setCurrentIndex(0)
    assert (
        not panel.analyze_button.isEnabled() and not panel.validate_button.isEnabled()
    )
    assert not panel.view.isEnabled()


@pytest.mark.parametrize("analyze", [True, False])
def test_stale_registry_and_failed_snapshot(desktop, panel, analyze):
    path = desktop.registry.path
    path.write_bytes(path.read_bytes() + b" ")
    panel.start(analyze)
    until(lambda: panel.job is None)
    assert panel.status.text().endswith(" failed")
    assert "Registry changed on disk" in panel.log.toPlainText()
    assert panel.validate_button.isEnabled()
    if analyze:
        (directory,) = Path(panel.root.text()).iterdir()
        desktop.show_run(directory)
        assert desktop.results.saved["status"] == "failed"
        assert "Registry changed" in desktop.results.summary.toPlainText()


def test_browse_test_criteria_and_invalid_snapshot(desktop, tmp_path):
    directory = runs.analyze_and_save(
        desktop.registry.path,
        catalog(),
        KEYS,
        recordings="first",
        pareto=PARETO,
        output_root=tmp_path / "history",
    )
    browser = desktop.results
    desktop.show_run(directory)
    for name in ("Pareto", "Sessions", "Objects", "Eligibility"):
        browser.names.setCurrentText(name)
        assert browser.model.rows == browser.saved["tables"][name.lower()]
        assert browser.model.rowCount() > 0
    browser.open(tmp_path)
    assert "Could not open" in browser.message.text()
    assert browser.directory == directory
    data = browser.saved.copy()
    data["artifacts"] = [*data["artifacts"], "../file.csv", "unrelated.exe"]
    (directory / "run.json").write_text(json.dumps(data))
    browser.open(directory)
    assert browser.artifacts.findText("../file.csv") == -1
    assert browser.artifacts.findText("unrelated.exe") == -1


def test_cancel_during_export_retains_completed_tables(desktop, panel, monkeypatch):
    select(desktop, 2)
    writing = Event()
    release = Event()
    write = runs.write_csv

    def hold(path, name, rows):
        writing.set()
        assert release.wait(15)
        write(path, name, rows)

    monkeypatch.setattr(runs, "write_csv", hold)
    panel.analyze_button.click()
    try:
        until(writing.is_set)
        panel.stop.click()
        assert panel.status.text().startswith("Cancellation requested")
    finally:
        release.set()
    until(lambda: panel.job is None)
    panel.view.click()
    saved = desktop.results.saved
    assert saved["status"] == "cancelled" and saved["stopped_at"]["stage"] == "export"
    assert saved["batch_summarized"] and saved["tables"]["objects"]
    assert set(saved["export_sha256"]) == {"measurements.csv"}
    assert desktop.results.artifacts.count() == 1
    assert desktop.results.artifacts.currentText() == "measurements.csv"
    assert not list(panel.directory.glob("*.part"))


def test_unwritable_output_reports_failure_and_allows_retry(panel, tmp_path):
    file = tmp_path / "file"
    file.write_text("unchanged")
    panel.root.setText(str(file))
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Analysis failed"
    assert "Traceback" in panel.log.toPlainText()
    assert file.read_text() == "unchanged" and not panel.view.isEnabled()
    panel.validate_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Validation complete"


def test_repeatability_preview_and_cli(desktop, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from test_repeatability import included, publication

    from astronomical_frame_selection.analysis.repeatability import analyze
    from astronomical_frame_selection.storage.repeatability import prepare

    panel = desktop.repeatability
    desktop.tabs.setCurrentWidget(panel)
    plan = included(publication(tmp_path))
    panel.set_plan(plan)
    panel.calculate()
    until(lambda: panel.job is None)
    assert panel.tables == analyze(prepare(plan)), panel.message.text()
    assert panel.table.rowCount() == 15
    panel.tabs.setCurrentIndex(2)
    assert panel.chart.scene().items()
    panel.s.setText("1000")
    until(lambda: not panel.timer.isActive())
    assert panel.tables == analyze(prepare(plan), 1000, 0)
    monkeypatch.setattr(
        QFileDialog, "getExistingDirectory", lambda *_: str(tmp_path / "gui")
    )
    panel.publish()
    until(lambda: panel.job is None)
    gui = next((tmp_path / "gui").glob("h3-*"))
    result = invoke(
        tmp_path,
        "repeatability",
        "--manifest",
        gui / "h3.json",
        "--output-root",
        tmp_path / "cli",
    )
    assert result.returncode == 0, result.stderr
    for path in [*gui.glob("*.csv"), gui / "sensitivity.json"]:
        assert (
            path.read_bytes() == (Path(result.stdout.strip()) / path.name).read_bytes()
        )
    panel.inputs.item(0, 1).setText("edited")
    assert not panel.tables and not panel.tabs.isTabEnabled(1)


def test_lunar_profile_gui_cli_and_review(desktop, panel, tmp_path):
    from test_lunar import lunar_fixture

    from astronomical_frame_selection.gui.project import RecordingForm

    path = lunar_fixture(tmp_path / "moon")
    desktop.open_registry(path)
    select(desktop, 0)
    form = RecordingForm(desktop, desktop.registry)
    assert form.fields["lunar_feature"].isEnabled()
    form.close()
    panel.profile.setCurrentIndex(panel.profile.findData("lunar"))
    panel.scope.setCurrentIndex(1)
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Analysis complete", panel.log.toPlainText()
    assert "Verified scores 15" in panel.log.toPlainText()
    panel.view.click()
    gui = desktop.results.saved
    assert "lunar_delta" in desktop.results.model.fields
    assert "review_alignment" in desktop.results.summary.toPlainText()
    assert desktop.results.artifact("measurements.csv")
    desktop.tabs.setCurrentIndex(0)
    desktop.compare.setChecked(True)
    for label in desktop.contrast_labels:
        assert all(delta in label.text() for delta in ("ΔS", "ΔN", "ΔC"))
    desktop.editor.remove()
    assert not any(label.text() for label in desktop.contrast_labels)
    result = invoke(
        tmp_path, "analyze", "--profile", "lunar", "--registry", path, "--all"
    )
    assert result.returncode == 0, result.stderr
    assert "review_alignment" in result.stderr
    cli = runs.read_run(Path(result.stdout.strip()))
    assert cli["settings"] == gui["settings"] and cli["recordings"] == gui["recordings"]
    for key, rows in cli["tables"].items():
        assert gui["tables"][key] == [dict(row, run_id=gui["run_id"]) for row in rows]


def test_contrast_profile_gui_cli_and_review(desktop, panel, tmp_path):
    from test_contrast import fixture

    path = fixture(tmp_path / "moon")
    desktop.open_registry(path)
    select(desktop, 0)
    panel.profile.setCurrentIndex(panel.profile.findData("contrast"))
    panel.scope.setCurrentIndex(1)
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Analysis complete", panel.log.toPlainText()
    assert "Verified scores 9" in panel.log.toPlainText()
    panel.view.click()
    gui = desktop.results.saved
    assert "delta_ratio" in desktop.results.model.fields
    assert desktop.results.artifact("measurements.csv")
    desktop.tabs.setCurrentIndex(0)
    desktop.compare.setChecked(True)
    assert all("ΔC" in label.text() for label in desktop.contrast_labels)
    desktop.editor.remove()
    assert all(not label.text() for label in desktop.contrast_labels)
    result = invoke(
        tmp_path, "analyze", "--profile", "contrast", "--registry", path, "--all"
    )
    assert result.returncode == 0, result.stderr
    cli = runs.read_run(Path(result.stdout.strip()))
    assert gui["settings"] == cli["settings"]
    assert gui["recordings"] == cli["recordings"]
    for key, rows in cli["tables"].items():
        assert gui["tables"][key] == [dict(row, run_id=gui["run_id"]) for row in rows]


def test_planetary_profile_gui_cli_parity(desktop, panel, tmp_path):
    from test_planetary import planet_fixture

    path = planet_fixture(tmp_path / "planet", "saturn", color=True)
    desktop.open_registry(path)
    panel.profile.setCurrentIndex(1)
    panel.scope.setCurrentIndex(1)
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Analysis complete", panel.log.toPlainText()
    assert "Verified scores 12" in panel.log.toPlainText()
    panel.view.click()
    gui = desktop.results.saved
    result = invoke(
        tmp_path, "analyze", "--profile", "planetary", "--registry", path, "--all"
    )
    assert result.returncode == 0, result.stderr
    cli = runs.read_run(Path(result.stdout.strip()))
    assert gui["settings"] == cli["settings"]
    assert gui["recordings"] == cli["recordings"]
    assert gui["tables"]["pareto"]
    for key, rows in cli["tables"].items():
        assert gui["tables"][key] == [dict(row, run_id=gui["run_id"]) for row in rows]


def test_desktop_intake_to_summary(desktop, panel, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QInputDialog, QMessageBox
    from test_project import stack

    from astronomical_frame_selection.gui.project import (
        ImportForm,
        RecordingForm,
        SessionForm,
    )

    monkeypatch.setattr(QMessageBox, "warning", lambda *a: pytest.fail(str(a[2])))
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "new.json"), "")
    )
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **kw: ("25, 100", True))
    desktop.tabs.setCurrentIndex(0)
    desktop.new_project()
    assert (
        desktop.session_button.isEnabled() and not desktop.recording_button.isEnabled()
    )

    def session(dialog):
        dialog.session.setText("night")
        dialog.submit()
        return dialog.result()

    def recording(dialog):
        dialog.name.setText("capture")
        dialog.fields["equipment"].setText("test")
        dialog.submit()
        return dialog.result()

    def links(dialog):
        dialog.load([stack(tmp_path, p).path for p in (25, 100)])
        dialog.inputs[25][3].setText("19")
        dialog.submit()
        return dialog.result()

    for form, action, button in [
        (SessionForm, session, desktop.session_button),
        (RecordingForm, recording, desktop.recording_button),
        (ImportForm, links, desktop.import_button),
    ]:
        monkeypatch.setattr(form, "exec", action)
        assert button.isEnabled()
        button.click()
    assert desktop.record.metadata["equipment"] == "test"
    assert [s.selected_frame_count for s in desktop.record.stacks] == [19, None]
    desktop.compare.click()
    desktop.editor.add(2, 3, 14, 16)
    desktop.editor.add(21, 5, 8, 8)
    desktop.editor.purpose.setCurrentText("On object noise")
    QApplication.processEvents()
    assert not desktop.import_button.isEnabled()
    desktop.fit()
    until(lambda: desktop.verify_button.isEnabled())
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes
    )
    desktop.verify_button.click()
    assert desktop.check.verified
    desktop.tabs.setCurrentWidget(panel)
    panel.scope.setCurrentIndex(2)
    panel.profile.setCurrentIndex(1)
    panel.analyze_button.click()
    until(lambda: panel.job is None)
    assert panel.status.text() == "Analysis complete", panel.log.toPlainText()
    panel.view.click()
    browser = desktop.results
    browser.names.setCurrentText("Sessions")
    rows = browser.model.rows
    assert len(rows) == 6
    for row in rows:
        assert row["count"] == 1
        if row["statistic"] == "median_change":
            assert row["minimum"] == row["maximum"] == row["value"]
            assert row["zero"] + row["negative"] + row["positive"] == 1
    assert browser.saved["diagnostics"]["verified_scores"] == 4


def test_history_filters_and_switch_to_native(desktop, tmp_path):
    from test_project import publication

    path = publication(tmp_path)
    browser = desktop.results
    browser.open_history(path)
    assert browser.study and browser.model.rowCount() == 2
    browser.filters["object_id"].setCurrentText("saturn")
    assert browser.model.rowCount() == 1 and browser.model.rows[0]["recording"] == "a"
    browser.names.setCurrentText("Summary")
    assert (
        browser.model.rowCount() == 1
        and not browser.filters["recording_id"].isEnabled()
    )
    (path.parent / "scores.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        browser.artifact("scores.csv")
    browser.open_history(path)
    assert "Could not verify" in browser.message.text()
    result = invoke(tmp_path, "analyze", "--registry", desktop.registry.path, "--all")
    browser.open(Path(result.stdout.strip()))
    assert browser.study is None and browser.names.currentText() == "Measurements"
    browser.filters["recording_id"].setCurrentText("first")
    assert {row["recording_id"] for row in browser.model.rows} == {"first"}


def test_batch_scope_separates_sessions_objects_and_roles(desktop, panel, tmp_path):
    from test_project import project

    from astronomical_frame_selection.domain import DatasetRole, RecordingId
    from astronomical_frame_selection.storage.project import add_recording, add_session

    reg, _ = project(tmp_path)
    reg = add_session(reg, "moon", "next")
    reg = add_session(reg, "jupiter", "s")
    for obj, session, name, role in [
        ("moon", "s", "b", "main"),
        ("moon", "s", "pilot", "pilot"),
        ("moon", "next", "c", "main"),
        ("jupiter", "s", "d", "main"),
    ]:
        reg = add_recording(reg, RecordingId(obj, session, name), DatasetRole(role), {})
    desktop.display_project(reg)
    for index, count in [(2, 2), (3, 3), (1, 5)]:
        panel.scope.setCurrentIndex(index)
        panel.validate_button.click()
        until(lambda: panel.job is None)
        assert f"Inspected {count} recordings" in panel.log.toPlainText()
    desktop.tree.setCurrentItem(desktop.tree.topLevelItem(0).child(1))
    assert desktop.record is None and not desktop.import_button.isEnabled()


def test_interactive_recommendations(desktop, tmp_path, monkeypatch):
    from test_planetary import planet_fixture

    from astronomical_frame_selection.gui.recommendations import Comparison

    path = planet_fixture(tmp_path / "planet", color=True)
    directory = runs.run_profile(
        path, None, tmp_path, lambda e: None, Event(), profile="planetary"
    )
    browser = desktop.results
    browser.open(directory)
    panel = browser.recommendations
    desktop.tabs.setCurrentWidget(browser)
    browser.tabs.setCurrentWidget(panel)
    QApplication.processEvents()
    assert panel.table.rowCount() == 6, panel.summary.text()
    assert (
        panel.limit.value() == 5 and len(panel.canvas.figure.axes[0].collections) == 6
    )
    pair = Comparison(panel, panel.groups[0], 0, 1)
    assert all(v.pixels is not None for v in pair.views)
    pair.load(1, panel.groups[0].points[0].path)
    assert pair.views[1].pixels is None
    pair.close()
    monkeypatch.setattr(
        "astronomical_frame_selection.gui.recommendations.decode_tiff",
        lambda *a, **k: pytest.fail("Unexpected TIFF access"),
    )
    panel.strategy.setCurrentIndex(1)
    assert not panel.limit.isEnabled()
    panel.strategy.setCurrentIndex(0)
    panel.limit.setValue(2.5)
    assert "2.5%" in panel.summary.text()
    output = tmp_path / "gui.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(output), ""))
    panel.save.click()
    result = invoke(tmp_path, "recommend", directory, "--tolerance", "2.5")
    assert result.returncode == 0, result.stderr
    assert output.read_text(encoding="utf-8") == result.stdout


@pytest.mark.parametrize("width,height", [(1024, 700), (1250, 780)])
def test_recommendation_columns_and_axes(desktop, width, height):
    from PySide6.QtGui import QFontMetrics

    from astronomical_frame_selection.analysis.recommendations import Candidates, Point
    from astronomical_frame_selection.domain import RecordingId

    points = (
        Point("reference", "100", 10899.12345, 179.250138, True),
        Point("p25", "25", 10504.12345, 119.500092, True),
        Point("p5", "5", 10000, 129, False),
    )
    panel = desktop.results.recommendations
    desktop.resize(width, height)
    desktop.tabs.setCurrentWidget(desktop.results)
    desktop.results.tabs.setEnabled(True)
    desktop.results.tabs.setCurrentWidget(panel)
    panel.populate(
        [Candidates("test", RecordingId("jupiter", "night", "one"), "main", points)]
    )
    QApplication.processEvents()
    assert panel.table.item(1, 2).text() == "Recommended"
    assert panel.table.currentRow() == 0 and "highlighted" in panel.compare.text()
    for row in range(len(points)):
        for column in range(panel.table.columnCount()):
            item = panel.table.item(row, column)
            assert (
                panel.table.columnWidth(column)
                >= QFontMetrics(item.font()).horizontalAdvance(item.text()) + 12
            )
    axis = panel.canvas.figure.axes[0]
    assert axis.get_xlabel().startswith("S ") and axis.get_ylabel().startswith("N ")
    assert [c.get_offsets().tolist()[0] for c in axis.collections] == [
        [p.sharpness, p.noise] for p in points
    ]
