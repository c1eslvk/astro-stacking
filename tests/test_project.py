"""Exercise project intake and the read-only external evidence format."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest
import tifffile

from astronomical_frame_selection.domain import DatasetRole, RecordingId
from astronomical_frame_selection.storage.history import read_history
from astronomical_frame_selection.storage.project import (
    Assignment,
    add_recording,
    add_session,
    create_project,
    import_stacks,
)
from astronomical_frame_selection.storage.registry import resolve_scope
from astronomical_frame_selection.storage.tiff import inspect_tiff


def project(root):
    registry = create_project(root / "study.json", (25, 100))
    registry = add_session(registry, "moon", "s")
    registry = add_recording(
        registry,
        RecordingId("moon", "s", "a"),
        DatasetRole.MAIN,
        {"equipment": "camera"},
    )
    (record,) = resolve_scope(registry, all_recordings=True)
    return registry, record


def stack(root, p, h=30):
    path = root / f"test_p{p}.tif"
    tifffile.imwrite(path, np.full((h, 40, 3), p, np.uint16), photometric="rgb")
    return Assignment(p, path, inspect_tiff(path, fingerprint=True))


def test_project_optional_and_portable(tmp_path):
    reg, rec = project(tmp_path)
    rows = [stack(tmp_path, p) for p in (25, 100)]
    reg = import_stacks(reg, rec, rows)
    (rec,) = resolve_scope(reg, all_recordings=True)
    assert rec.metadata["equipment"] == "camera"
    assert rec.metadata["original_frame_count"] is rec.metadata["capture_time"] is None
    for link, entry in zip(rec.stacks, rows, strict=True):
        assert link.selected_frame_count is None
        assert link.source_path == entry.path.name
        assert (
            link.metadata["tiff_sha256"]
            == hashlib.sha256(entry.path.read_bytes()).hexdigest()
        )
    original = reg.path.read_bytes()
    with pytest.raises(FileExistsError):
        create_project(reg.path)
    with pytest.raises(ValueError):
        add_session(reg, "moon", "s")
    assert original == reg.path.read_bytes()


def test_stale_registry_and_decimal_preservation(tmp_path):
    reg, _ = project(tmp_path)
    text = reg.path.read_text().replace('"camera"', "0.12345678901234567890123")
    reg.path.write_text(text)
    with pytest.raises(ValueError, match="changed"):
        add_session(reg, "moon", "second")
    from astronomical_frame_selection.storage.registry import read_registry

    reg = add_session(read_registry(reg.path), "moon", "second")
    assert "0.12345678901234567890123" in reg.path.read_text()


@pytest.mark.parametrize(
    "problem", ["geometry", "duplicate", "changed", "percentage", "count"]
)
def test_failed_mapping_keeps_registry(tmp_path, problem):
    reg, rec = project(tmp_path)
    before = reg.path.read_bytes()
    a, b = (
        stack(tmp_path, 25),
        stack(tmp_path, 100, 31 if problem == "geometry" else 30),
    )
    if problem == "duplicate":
        b = Assignment(100, a.path, a.header)
    if problem == "changed":
        a.path.write_bytes(b.path.read_bytes())
    if problem == "percentage":
        b = Assignment(25, b.path, b.header)
    if problem == "count":
        b = Assignment(100, b.path, b.header, -1)
    with pytest.raises(ValueError):
        import_stacks(reg, rec, [a, b], confirm=lambda warnings: True)
    assert reg.path.read_bytes() == before


def test_partial_and_reused_source_warning(tmp_path):
    reg, rec = project(tmp_path)
    a = stack(tmp_path, 25)
    with pytest.raises(ValueError, match="100%"):
        import_stacks(reg, rec, [a])
    reg = import_stacks(reg, rec, [a], confirm=lambda w: True)
    reg = add_recording(reg, RecordingId("moon", "s", "b"), DatasetRole.MAIN, {})
    _, other = resolve_scope(reg, all_recordings=True)
    with pytest.raises(ValueError, match="Same file"):
        import_stacks(reg, other, [a])


def publication(root: Path) -> Path:
    folder = root / "docs" / "published"
    folder.mkdir(parents=True)
    path = folder / "manifest.json"
    files = {
        "scores.csv": b"run_id,planet,session,recording,status\nx,saturn,s,a,verified\nx,jupiter,s,b,verified\n",
        "summary.csv": b"run_id,planet,session,n\nx,saturn,s,1\nx,jupiter,s,1\n",
        "curves.pdf": b"pdf",
        "curves.png": b"png",
    }

    def digest(data):
        return hashlib.sha256(data).hexdigest()

    for name, data in files.items():
        (folder / name).write_bytes(data)
    published = {name: digest(data) for name, data in files.items()}
    files["start.json"] = json.dumps(
        {"run_id": "x", "config": {"decision": "D74"}}
    ).encode()
    files["complete.json"] = json.dumps(
        {"stack_count": 2, "sha256": published}
    ).encode()
    archive = root / "D74-evidence.zip"
    with ZipFile(archive, "w") as bundle:
        for name, data in files.items():
            bundle.writestr("source/x/" + name, data)
    path.write_text(
        json.dumps(
            dict(
                run="x",
                archive=archive.name,
                archive_sha256=digest(archive.read_bytes()),
                published=published,
                sha256={"source/x/" + k: digest(v) for k, v in files.items()},
            )
        )
    )
    return path


@pytest.mark.parametrize("tamper", ["archive", "publication", "member", "run", "path"])
def test_history_checks_every_source(tmp_path, tamper):
    path = publication(tmp_path)

    def snapshot():
        return {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    before = snapshot()
    study = read_history(path)
    assert len(study.tables["scores"]) == 2 and study.start["run_id"] == "x"
    assert snapshot() == before
    m = json.loads(path.read_text())
    if tamper == "archive":
        (tmp_path / m["archive"]).write_bytes(b"bad")
    if tamper == "publication":
        (path.parent / "scores.csv").write_bytes(b"bad")
    if tamper == "member":
        m["sha256"]["source/x/start.json"] = "0" * 64
    if tamper == "run":
        m["run"] = "wrong"
    if tamper == "path":
        m["archive"] = "../D74-evidence.zip"
    path.write_text(json.dumps(m))
    with pytest.raises(ValueError):
        read_history(path)


def test_adding_variant_requires_fresh_review(tmp_path):
    from astronomical_frame_selection.domain import (
        ImageSize,
        Region,
        RegionPurpose,
        RoiSelection,
    )
    from astronomical_frame_selection.storage.inspection import inspect_recording_inputs
    from astronomical_frame_selection.storage.roi import save_roi

    reg, rec = project(tmp_path)
    ref = stack(tmp_path, 100)
    reg = import_stacks(reg, rec, [ref], confirm=lambda warnings: True)
    roi = RoiSelection(
        "p100", ImageSize(40, 30), (Region("disk", RegionPurpose.DETAIL, 2, 2, 10, 10),)
    )
    reg = save_roi(reg, rec.id, roi, reviewed={"p100": ref.header.sha256})
    (rec,) = resolve_scope(reg, all_recordings=True)
    assert inspect_recording_inputs(reg, rec).verified
    candidate = stack(tmp_path, 25)
    with pytest.raises(ValueError, match="manual review"):
        import_stacks(reg, rec, [candidate])
    reg = import_stacks(reg, rec, [candidate], confirm=lambda warnings: True)
    (rec,) = resolve_scope(reg, all_recordings=True)
    review = inspect_recording_inputs(reg, rec)
    assert review.roi == roi and not review.verified
