import json
from dataclasses import replace
from pathlib import Path

import pytest
from test_workflow import registry_fixture

from astronomical_frame_selection.storage.inspection import inspect_recording_inputs
from astronomical_frame_selection.storage.registry import read_registry, resolve_scope
from astronomical_frame_selection.storage.roi import clear_roi, save_roi


def test_clear_rejects_external_changes(tmp_path):
    path = registry_fixture(tmp_path)
    registry = read_registry(path)
    (rec,) = resolve_scope(registry, recording="first")
    updated = path.read_bytes() + b" "
    path.write_bytes(updated)
    with pytest.raises(ValueError, match="changed on disk"):
        clear_roi(registry, rec.id)
    assert path.read_bytes() == updated


def test_insert_and_replace_only_selected_recording(tmp_path):
    path = registry_fixture(tmp_path)
    doc = json.loads(path.read_bytes())
    sessions = doc["objects"][0]["sessions"]
    sessions.append(
        {"session_id": "other", "recordings": [dict(sessions[0]["recordings"][2])]}
    )
    row = sessions[-1]["recordings"][0]
    del row["roi"]
    row["metadata"] = {"quoted": '}, "roi": {}', "precision": 0.125}
    path.write_text(json.dumps(doc, indent=2).replace("0.125", "0.125000000000000001"))
    registry = read_registry(path)
    records = resolve_scope(registry, all_recordings=True)
    roi = inspect_recording_inputs(registry, records[2]).roi
    for _ in range(2):
        registry = save_roi(registry, records[-1].id, roi)
        assert "0.125000000000000001" in path.read_text()
        current = resolve_scope(registry, all_recordings=True)
        assert current[:-1] == records[:-1]
        assert current[-1].roi["verification"]["status"] == "pending"


@pytest.mark.parametrize(
    "problem", ["missing", "changed", "stale", "bounds", "conflict", "publish"]
)
def test_failed_save_preserves_registry(tmp_path, problem, monkeypatch):
    path = registry_fixture(tmp_path)
    if problem == "conflict":
        doc = json.loads(path.read_bytes())
        stacks = doc["objects"][0]["sessions"][0]["recordings"][2]["stacks"]
        stacks[0]["retained_percent"] = 100
        path.write_text(json.dumps(doc))
    registry = read_registry(path)
    (rec,) = resolve_scope(registry, recording="first")
    check = inspect_recording_inputs(registry, rec)
    roi = check.roi
    reviewed = {h.stack.id.stack_id: h.header.sha256 for h in check.headers}
    if problem == "missing":
        del reviewed["25"]
    if problem == "changed":
        rec.stacks[0].path.write_bytes(rec.stacks[0].path.read_bytes() + b"changed")
    if problem == "stale":
        path.write_bytes(path.read_bytes() + b" ")
    if problem == "bounds":
        roi = replace(roi, regions=(replace(roi.regions[0], x=3),))
    if problem == "publish":

        def fail(self, target):
            raise PermissionError("locked")

        monkeypatch.setattr(Path, "replace", fail)
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises((ValueError, PermissionError)):
        save_roi(registry, rec.id, roi, reviewed=reviewed)
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}


def test_restored_reference_requires_review(tmp_path):
    path = registry_fixture(tmp_path)
    stack = tmp_path / "first-100.tif"
    data = stack.read_bytes()
    stack.unlink()
    registry = read_registry(path)
    (rec,) = resolve_scope(registry, recording="first")
    check = inspect_recording_inputs(registry, rec)
    assert not check.verified
    registry = save_roi(
        registry,
        rec.id,
        replace(check.roi, basis_stack_id="25"),
        reviewed={"25": check.headers[0].header.sha256},
    )
    (rec,) = resolve_scope(registry, recording="first")
    assert inspect_recording_inputs(registry, rec).verified
    stack.write_bytes(data)
    assert not inspect_recording_inputs(registry, rec).verified
