"""Synthetic RGB16 only. No observation data or previous runs are required."""

import csv
import json
from math import sqrt
from pathlib import Path
from threading import Event

import numpy as np
import pytest
import tifffile

from astronomical_frame_selection import runs, workflow
from astronomical_frame_selection.analysis.contrast import (
    CONTRAST,
    PRIMARY,
    WINDOWS,
    contrast,
)
from astronomical_frame_selection.analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
)
from astronomical_frame_selection.storage.inspection import inspect_recording_inputs
from astronomical_frame_selection.storage.registry import read_registry, resolve_scope
from astronomical_frame_selection.verification import contrast_scalar


def fixture(root: Path, target="Moon", role="main", black=False, missing=False) -> Path:
    root.mkdir(exist_ok=True)
    w, h = {"moon": (32, 32), "jupiter": (14, 16), "saturn": (10, 12)}.get(
        target.casefold(), (10, 12)
    )
    stacks = []
    rng = np.random.default_rng(501)
    for p in [5, 25] if missing else [5, 25, 100]:
        pixels = rng.integers(1, 65535, (40, 40, 3), dtype=np.uint16)
        pixels[4, 4] = [0, 65535, 0]
        if black and p == 5:
            pixels[4:7, 4:7] = 0
        tifffile.imwrite(root / f"{p}.tif", pixels, photometric="rgb")
        stacks.append(dict(stack_id=str(p), retained_percent=p, path=f"{p}.tif"))
    roi = dict(
        basis_stack_id="25",
        source_width=40,
        source_height=40,
        regions=[
            dict(region_id="feature", purpose="detail", x=3, y=4, width=w, height=h)
        ],
    )
    recording = dict(recording_id="r", dataset_role=role, stacks=stacks, roi=roi)
    data = dict(
        format_version=1,
        study_settings=dict(expected_percentages={role: [5, 25, 100]}),
        objects=[
            dict(
                object_id=target,
                sessions=[dict(session_id="s", recordings=[recording])],
            )
        ],
    )
    path = root / "experiment.json"
    path.write_text(json.dumps(data))
    registry = read_registry(path)
    (rec,) = resolve_scope(registry, all_recordings=True)
    check = inspect_recording_inputs(registry, rec)
    roi["verification"] = dict(
        status="verified",
        scope_sha256=check.review_scope_sha256,
        reviewed_stack_ids=[h.stack.id.stack_id for h in check.headers],
    )
    path.write_text(json.dumps(data))
    return path


def analyze(path):
    return workflow.analyze(path, MetricCatalog(CONTRAST), {key: {} for key in WINDOWS})


def score(values, size=5):
    return contrast(
        np.repeat(values[..., None], 3, axis=2).astype(float), None, {"window_px": size}
    )


def test_analytic_and_affine():
    a = np.array([80] * 12 + [120] * 12 + [100]).reshape(5, 5)
    assert score(a).score == pytest.approx(sqrt(384) / 100)
    assert score(2 * a).score == pytest.approx(score(a).score)
    assert score(a + 100).score == pytest.approx(score(a).score / 2)
    assert score(2 * a - 100).score == pytest.approx(score(a).score * 2)
    assert score(np.ones((6, 7))).score == 0
    assert score(np.zeros((6, 7))).code == "nonpositive_window_mean"


@pytest.mark.parametrize("size", [3, 5, 7])
def test_texture_and_symmetries(size):
    rng = np.random.default_rng(47)
    a = rng.integers(100, 300, (12, 10))
    result = score(a, size)
    assert np.median(result.stages["window_ratios"]) == result.score
    for transformed in (a.T, a[::-1], a[:, ::-1]):
        assert score(transformed, size).score == pytest.approx(result.score)
    # A gradual ramp, a blurred stripe pattern and noise alone are distinct controls.
    _, x = np.indices((12, 10))
    stripes = 100 + 50 * (x % 2)
    blurred = (stripes + np.roll(stripes, 1, axis=1)) / 2
    assert score(stripes, size).score > score(blurred, size).score == 0
    assert score(100 + x, size).score > 0
    assert score(blurred + rng.integers(-2, 3, x.shape), size).score > 0


@pytest.mark.parametrize(
    "target,count,role",
    [("Jupiter", 120, "main"), ("saturn", 48, "pilot"), ("Moon", 784, "main")],
)
def test_three_scales(tmp_path, target, count, role):
    run = analyze(fixture(tmp_path, target, role))
    (rec,) = run.recordings
    assert len(rec.verification) == len(rec.comparisons) == 9
    assert not rec.membership
    for v in rec.verification:
        assert not v.failure
        assert v.primary_delta == pytest.approx(v.independent_delta)
        if v.metric_id == PRIMARY:
            assert v.stages["window_ratios"].count == count
            assert v.zero_rgb == (1, 0, 1) and v.maximum_rgb == (0, 1, 0)
    assert all(m.recording_count == 1 for m in run.objects[0].sessions[0].medians)


def test_partial_support_per_scale(tmp_path):
    run = analyze(fixture(tmp_path, black=True))
    assert sum(not m.available for m in run.recordings[0].measurements) == 1
    for m in run.objects[0].sessions[0].medians:
        assert m.recording_count == int(WINDOWS[m.metric_id] != 3)


def test_missing_ref(tmp_path):
    rec = analyze(fixture(tmp_path, missing=True)).recordings[0]
    assert all(m.available for m in rec.measurements)
    assert all(c.difference.code == "reference_unavailable" for c in rec.comparisons)


def test_independent_failure(tmp_path, monkeypatch):
    original = contrast_scalar.reference

    def corrupt(patch, width):
        result = original(patch, width)
        if width == 5:
            result["window_ratios"][0][0] += 1
        return result

    monkeypatch.setattr(contrast_scalar, "reference", corrupt)
    rec = analyze(fixture(tmp_path)).recordings[0]
    assert sum(v.failure is not None for v in rec.verification) == 3
    for m in rec.measurements:
        assert m.available == (m.metric_id != PRIMARY)


def test_unverified_change_and_wrong_size(tmp_path):
    from test_planetary import planet_fixture

    rec = analyze(planet_fixture(tmp_path / "small", width=13)).recordings[0]
    assert {m.outcome.code for m in rec.measurements} == {"incomplete_support"}
    path = fixture(tmp_path)
    (tmp_path / "5.tif").write_bytes((tmp_path / "25.tif").read_bytes())
    rec = analyze(path).recordings[0]
    assert not rec.verification
    assert all(not m.available for m in rec.measurements)


def test_mixed_targets_and_one_pixel_displacement(tmp_path):
    objects = []
    for target in ("moon", "saturn", "jupiter"):
        path = fixture(tmp_path / target, target)
        obj = json.loads(path.read_text())["objects"][0]
        for stack in obj["sessions"][0]["recordings"][0]["stacks"]:
            stack["path"] = f"{target}/{stack['path']}"
        objects.append(obj)
    registry_path = tmp_path / "mixed.json"
    registry_path.write_text(
        json.dumps(
            dict(
                format_version=1,
                study_settings=dict(expected_percentages={"main": [5, 25, 100]}),
                objects=objects,
            )
        )
    )
    registry = read_registry(registry_path)
    for rec, obj in zip(
        resolve_scope(registry, all_recordings=True), objects, strict=True
    ):
        inspected = inspect_recording_inputs(registry, rec)
        obj["sessions"][0]["recordings"][0]["roi"]["verification"]["scope_sha256"] = (
            inspected.review_scope_sha256
        )
    registry_path.write_text(
        json.dumps(
            dict(
                format_version=1,
                study_settings=dict(expected_percentages={"main": [5, 25, 100]}),
                objects=objects,
            )
        )
    )
    run = analyze(registry_path)
    assert len(run.objects) == 3
    assert all(
        len(rec.verification) == 9 and all(not v.failure for v in rec.verification)
        for rec in run.recordings
    )
    # A uniform ramp has a fixed absolute spread and a varying local mean.
    _, x = np.indices((12, 11))
    for size in WINDOWS.values():
        assert score(100 + x[:, :-1], size).score > score(100 + x[:, 1:], size).score


def test_frozen_method():
    with pytest.raises(ConfigurationError):
        MetricCatalog(CONTRAST).resolve({PRIMARY: {"window_px": 7}})


def test_csv_and_snapshot(tmp_path):
    directory = runs.run_profile(
        fixture(tmp_path), None, tmp_path, lambda _: None, Event(), profile="contrast"
    )
    data = runs.read_run(directory)
    assert data["diagnostics"]["verified_scores"] == 9
    assert data["settings"]["verification"]["method"] == "contrast.integer.v1"
    assert not data["tables"]["pareto"]
    assert list(directory.glob("figure-*.png"))
    with (directory / "measurements.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 9
    for row in rows:
        assert float(row["contrast_ratio"]) == float(row["value"])
        assert int(row["windows"]) == (33 - int(row["window_px"])) ** 2
        assert row["review_endpoints"] == "True"
        if row["stack_id"] == "100":
            assert float(row["delta_ratio"]) == 0
