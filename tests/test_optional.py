from pathlib import Path

import numpy as np
import pytest
import tifffile

from astronomical_frame_selection.quick import (
    Region,
    RegionPurpose,
    Strategy,
    measure,
    select,
    sources,
)


def images(tmp_path: Path) -> list[Path]:
    paths = [tmp_path / "żółć_AS_P005.tif", tmp_path / "unknown.tiff"]
    for i, p in enumerate(paths):
        tifffile.imwrite(
            p,
            np.random.default_rng(42).integers(
                10000, 30000, (80, 80, 3), dtype=np.uint16
            )
            + i,
        )
    return paths


def regions(moon: bool = False) -> list[Region]:
    return [
        Region("d", RegionPurpose.DETAIL, 2, 2, *((32, 32) if moon else (14, 16))),
        Region(
            "n", RegionPurpose.ON_OBJECT_NOISE, 42, 42, *((16, 16) if moon else (8, 8))
        ),
    ]


def test_quick(tmp_path: Path) -> None:
    paths = images(tmp_path)
    files = sources(paths)
    assert [f.suggestion for f in files] == [5, None]
    with pytest.raises(ValueError, match="Duplicate"):
        sources(paths * 2)
    rows = measure(files, "moon", regions(True), ["", ""])
    assert "delta_S" not in rows[0]
    assert not select(rows, "moon", Strategy.SHARP, 5).winners
    rows = measure(files, "jupiter", regions(), ["5", "100"])
    assert rows[1]["delta_S"] == 0
    assert all(select(rows, "jupiter", s, 5).winners for s in Strategy)


@pytest.mark.gui
def test_desktop_quick(tmp_path: Path) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from astronomical_frame_selection.gui.quick import Quick

    app = QApplication.instance() or QApplication([])
    q = Quick()
    q.load(images(tmp_path))
    q.editor.reset(regions())
    q.confirm()
    q.review.setChecked(True)
    q.compare()
    assert len(q.rows) == 2 and q.decision.winners
    q.load(images(tmp_path), q.document())
    assert not q.rows and not q.review.isChecked()
    q.close()
    app.processEvents()


@pytest.mark.gui
@pytest.mark.parametrize("target", ["jupiter", "saturn", "moon"])
def test_assist(target: str) -> None:
    pytest.importorskip("PySide6")
    from astronomical_frame_selection.gui.assist import propose

    image = np.full((90, 90, 3), 20000, dtype=np.uint16)
    image[:, :12] = 22000
    a, b = regions(target == "moon")
    r = propose(image, target, a, [b])
    assert r.width == {"jupiter": 14, "saturn": 10, "moon": 32}[target]
    assert propose(image, target, b, [r]) == b
    image[:] = 65535
    with pytest.raises(ValueError):
        propose(image, target, b, [])


def test_report(tmp_path: Path) -> None:
    pytest.importorskip("xlsxwriter")
    from zipfile import ZipFile

    from test_workflow import KEYS, PARETO, catalog, registry_fixture

    from astronomical_frame_selection.reporting.bundle import bundle
    from astronomical_frame_selection.runs import analyze_and_save, read_run

    directory = analyze_and_save(
        registry_fixture(tmp_path),
        catalog(),
        KEYS,
        output_root=tmp_path / "runs",
        recordings=["first"],
        pareto=PARETO,
    )
    saved = read_run(directory)
    out = bundle(tmp_path, saved)
    with ZipFile(out / "results.xlsx") as z:
        assert b"Recommendations" in z.read("xl/workbook.xml")
    assert (out / "report.pdf").read_bytes().startswith(b"%PDF")
    assert list(out.glob("*.svg"))
    with pytest.raises(ValueError):
        bundle(directory, saved)


def test_revision(tmp_path: Path) -> None:
    from test_workflow import registry_fixture

    from astronomical_frame_selection.storage.registry import read_registry
    from astronomical_frame_selection.storage.revision import parse_log, revision

    log = tmp_path / "test.txt"
    log.write_text(
        "PIPP (v2.5.9) Logfile\nSummary:\nPIPP version: v2.5.9\n Total input frames: 22\n Total output frames: 20:\n"
    )
    assert parse_log(log)["fields"]["pipp_output_count"] == 20
    log.write_text("<AutoStakkert>\n Frame count 20\n _stack_frames_percentage_1 25\n")
    assert parse_log(log)["fields"] == {
        "as_input_count": 20,
        "as_configured_percentages": [25],
    }
    path = registry_fixture(tmp_path)
    raw = path.read_bytes()
    reg = read_registry(path)
    rec = reg.objects[0].sessions[0].recordings[2]
    edited = revision(
        reg,
        rec,
        "new",
        {"night": "test"},
        {"iso": 300},
        {0: tmp_path / "second-100.tif"},
    )
    assert edited.objects[0].sessions[0].recordings[2].roi is None
    assert path.read_bytes() == raw and edited.study_metadata["project_notes"] == "new"


def test_preview_only(tmp_path: Path) -> None:
    from astronomical_frame_selection.storage.tiff import decode_tiff

    paths = images(tmp_path)
    for i, p in enumerate(paths):
        tifffile.imwrite(p, np.full((60, 60, 3), i, dtype=np.uint8))
    files = sources(paths)
    with pytest.raises(ValueError, match="preview only"):
        measure(files, "jupiter", regions(), ["", ""])
    with pytest.raises(ValueError):
        decode_tiff(paths[0])


def test_shift(tmp_path: Path) -> None:
    paths = images(tmp_path)
    tifffile.imwrite(paths[1], np.roll(tifffile.imread(paths[0]), 2, axis=1))
    rows = measure(sources(paths), "jupiter", regions(), ["", ""])
    assert not select(rows, "jupiter", Strategy.SHARP, 5).winners


@pytest.mark.gui
def test_h3_export(tmp_path: Path) -> None:
    pytest.importorskip("PySide6")
    from threading import Event

    from test_repeatability import included, planet_fixture

    from astronomical_frame_selection.gui.repeatability import publish_tables
    from astronomical_frame_selection.runs import run_profile

    run = run_profile(
        planet_fixture(tmp_path),
        None,
        tmp_path,
        lambda _: None,
        Event(),
        profile="planetary",
    )
    plan = included(run / "run.json")
    folder = publish_tables(plan, tmp_path)
    assert (folder / "results.xlsx").is_file() and (folder / "report.pdf").is_file()
    (run / "run.json").write_text("{}")
    with pytest.raises(ValueError):
        publish_tables(plan, tmp_path)
