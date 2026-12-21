"""Only generated, uncompressed RGB16 images enter these tests."""

import csv
import json
from pathlib import Path
from threading import Event

import numpy as np
import pytest
import tifffile

from astronomical_frame_selection import runs, workflow
from astronomical_frame_selection.analysis import lunar
from astronomical_frame_selection.analysis.comparisons import ParetoInputs
from astronomical_frame_selection.analysis.contrast import PRIMARY
from astronomical_frame_selection.analysis.lunar_review import alignment
from astronomical_frame_selection.analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
)
from astronomical_frame_selection.storage.inspection import inspect_recording_inputs
from astronomical_frame_selection.storage.recommendations import from_snapshot
from astronomical_frame_selection.storage.registry import read_registry, resolve_scope
from astronomical_frame_selection.verification import lunar_scalar


def lunar_fixture(
    root: Path,
    *,
    role="pilot",
    target="Moon",
    plain=16,
    control=True,
    missing=False,
    reviewed=True,
    mode="texture",
    margin=6,
) -> Path:
    root.mkdir(exist_ok=True)
    y, x = np.indices((80, 80))
    rng = np.random.default_rng(815)
    terrain = rng.integers(10000, 30000, (80, 80, 3), dtype=np.uint16)
    stacks = []
    for p in [5, 25] if missing else [5, 25, 100]:
        if mode == "texture":
            image = np.roll(terrain, (0, 2 if p == 5 else 0), axis=(0, 1)) + p
        else:
            layer = 5000 + p + 3 * x + 4 * y
            if mode == "black":
                layer[:40, :40] = 0
            layer[45:65, 45:65] = (
                1000 + x[45:65, 45:65] ** 2 + 3 * y[45:65, 45:65] ** 2 + p
            )
            if mode == "stripes":
                layer[45:65, 45:65] += (100 - p) * (x[45:65, 45:65] % 2)
            image = np.repeat(layer[:, :, None], 3, axis=2).astype(np.uint16)
        tifffile.imwrite(root / f"{p}.tif", image, photometric="rgb")
        stacks.append(dict(stack_id=f"s{p}", path=f"{p}.tif", retained_percent=p))
    regions = [
        dict(
            region_id="ridge", purpose="detail", x=margin, y=margin, width=32, height=32
        )
    ]
    if plain:
        anchor = 12 if plain == "overlap" else 47
        regions.append(
            dict(
                region_id="sea",
                purpose="on_object_noise",
                x=anchor,
                y=anchor,
                width=16,
                height=16 if plain == "overlap" else plain,
            )
        )
    if control:
        regions.append(
            dict(
                region_id="control",
                purpose="lunar_control",
                x=6,
                y=47,
                width=16,
                height=16,
            )
        )
    roi = dict(
        basis_stack_id="s25" if missing else "s100",
        source_width=80,
        source_height=80,
        regions=regions,
    )
    rec = dict(
        recording_id="capture",
        dataset_role=role,
        roi=roi,
        stacks=stacks,
        metadata={"lunar_feature": "test ridge", "lunar_illumination": "synthetic"},
    )
    data = dict(
        format_version=1,
        study_settings=dict(expected_percentages={role: [5, 25, 100]}),
        objects=[
            dict(object_id=target, sessions=[dict(session_id="test", recordings=[rec])])
        ],
    )
    path = root / "experiment.json"
    path.write_text(json.dumps(data))
    reg = read_registry(path)
    (record,) = resolve_scope(reg, all_recordings=True)
    inspection = inspect_recording_inputs(reg, record)
    if reviewed:
        roi["verification"] = dict(
            status="verified",
            scope_sha256=inspection.review_scope_sha256,
            reviewed_stack_ids=[h.stack.id.stack_id for h in inspection.headers],
        )
        path.write_text(json.dumps(data))
    return path


def analyze(path, **kwargs):
    return workflow.analyze(
        path,
        MetricCatalog(lunar.LUNAR),
        {m.implementation_id: {} for m in lunar.LUNAR},
        **kwargs,
    )


@pytest.mark.parametrize("role", ["main", "pilot"])
def test_profile_and_placement(tmp_path, role, monkeypatch):
    reads = []
    original = workflow.decode_tiff

    def track(path, **kwargs):
        reads.append(path)
        return original(path, **kwargs)

    monkeypatch.setattr(workflow, "decode_tiff", track)
    run = analyze(lunar_fixture(tmp_path, role=role))
    (rec,) = run.recordings
    assert len(set(reads)) == len(reads) == 3
    assert len(rec.verification) == len(rec.comparisons) == 15
    assert not rec.membership
    assert all(
        v.failure is None and v.primary_delta == pytest.approx(v.independent_delta)
        for v in rec.verification
    )
    for check in rec.verification:
        if check.metric_id == lunar.SHARP:
            assert check.stages["gx"].count == 784
        if check.metric_id == lunar.NOISE:
            assert check.stages["residual"].count == 256
            assert len(check.components_code_squared) == 6
    assert len(rec.lunar_reviews) == 9
    for row in rec.lunar_reviews:
        if row.metric == lunar.SHARP:
            shifted = row.stack.stack_id == "s5"
            assert row.offset == ((2, 0) if shifted else (0, 0))
            assert ("review_alignment" in row.flags) == shifted
        assert {"left", "right", "up", "down"} <= row.deltas.keys()
        if row.metric == lunar.NOISE:
            assert {"control16", "center8"} <= row.deltas.keys()


@pytest.mark.parametrize("mode", ["ramp", "stripes"])
def test_known_gradient_and_quadratic(tmp_path, mode):
    rec = analyze(lunar_fixture(tmp_path, mode=mode)).recordings[0]
    for v in rec.verification:
        assert not v.failure
        if v.metric_id == lunar.SHARP:
            assert v.primary == pytest.approx(25)
        if v.metric_id == lunar.NOISE:
            if mode == "ramp" or v.stack.stack_id == "s100":
                assert v.primary < 1e-9
            else:
                assert v.primary > 1


@pytest.mark.parametrize(
    "plain,reason",
    [(0, "missing_roi"), (8, "incomplete_support"), ("overlap", "overlapping_roi")],
)
def test_bad_plain_preserves_detail(tmp_path, plain, reason):
    rec = analyze(lunar_fixture(tmp_path, plain=plain)).recordings[0]
    for m in rec.measurements:
        if m.metric_id == lunar.NOISE:
            assert m.outcome.code == reason
        else:
            assert m.available


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"target": "saturn"}, "unsupported_target"),
        ({"reviewed": False}, "unverified_roi"),
    ],
)
def test_scope_guard(tmp_path, kwargs, code):
    rec = analyze(lunar_fixture(tmp_path, **kwargs)).recordings[0]
    assert not rec.verification and not rec.lunar_reviews
    assert {m.outcome.code for m in rec.measurements} == {code}


def test_missing_reference_and_margin(tmp_path):
    rec = analyze(
        lunar_fixture(tmp_path, missing=True, margin=0, control=False)
    ).recordings[0]
    assert all(m.available for m in rec.measurements)
    assert all(c.difference.code == "reference_unavailable" for c in rec.comparisons)
    assert all(not r.deltas for r in rec.lunar_reviews)
    assert {"alignment_unavailable", "control_not_supplied", "unavailable_left"} <= {
        f for r in rec.lunar_reviews for f in r.flags
    }


def test_black_shadow_and_flat_alignment(tmp_path):
    rec = analyze(lunar_fixture(tmp_path, mode="black")).recordings[0]
    assert all(
        m.outcome.code == "nonpositive_window_mean"
        for m in rec.measurements
        if m.metric_id == PRIMARY
    )
    assert alignment(np.ones((32, 32)), np.ones((40, 40))) == (None, None)
    assert all(
        "review_alignment" in r.flags
        for r in rec.lunar_reviews
        if r.metric == lunar.SHARP
    )


def test_lunar_guard(tmp_path):
    path = lunar_fixture(tmp_path, role="main")
    with pytest.raises(ConfigurationError):
        analyze(path, pareto=ParetoInputs(lunar.SHARP, lunar.NOISE))
    with pytest.raises(ConfigurationError):
        MetricCatalog(lunar.LUNAR).resolve({lunar.NOISE: {"size_px": 8}})


def test_scalar_mismatch_and_complete_metric_series(tmp_path, monkeypatch):
    original = lunar_scalar.reference

    def corrupt(patch, *, detail):
        result = original(patch, detail=detail)
        if not detail:
            result["components"][0] += 10
        return result

    monkeypatch.setattr(lunar_scalar, "reference", corrupt)
    run = analyze(lunar_fixture(tmp_path))
    assert sum(bool(v.failure) for v in run.recordings[0].verification) == 3
    for m in run.objects[0].sessions[0].medians:
        assert m.recording_count == int(m.metric_id != lunar.NOISE)


def test_cancellation_and_changed_inputs(tmp_path):
    path = lunar_fixture(tmp_path)
    cancel = Event()

    def halt(event):
        if event.stage == "verify":
            cancel.set()

    run = analyze(path, progress=halt, cancel=cancel)
    assert run.stopped_at and not run.objects
    (tmp_path / "5.tif").write_bytes((tmp_path / "25.tif").read_bytes())
    rec = analyze(path).recordings[0]
    assert not rec.verification and not rec.lunar_reviews
    assert not any(m.available for m in rec.measurements)


def test_control_unusable_keeps_nominal(tmp_path):
    path = lunar_fixture(tmp_path, control=False)
    rec = analyze(path).recordings[0]
    assert len(rec.verification) == 15
    for row in rec.lunar_reviews:
        if row.metric == lunar.NOISE:
            assert "control_not_supplied" in row.flags
            assert "control16" not in row.trials and "center8" in row.trials


def test_lunar_export(tmp_path):
    path = lunar_fixture(tmp_path, role="main")
    directory = runs.run_profile(
        path, None, tmp_path, lambda _: None, Event(), profile="lunar"
    )
    saved = runs.read_run(directory)
    assert saved["diagnostics"]["verified_scores"] == 15
    assert saved["settings"]["verification"]["method"] == "moon.scalar.v1"
    assert not saved["tables"]["pareto"] and from_snapshot(saved)[0].exclusion
    assert list(directory.glob("figure-*.pdf"))
    with (directory / "measurements.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert all(row["lunar_feature"] == "test ridge" for row in rows)
    for row in rows:
        if row["metric_id"] == lunar.NOISE:
            assert len(json.loads(row["components_code_squared"])) == 6
            assert "control16" in json.loads(row["trial_deltas"])
        if row["stack_id"] == "s100":
            assert float(row["lunar_delta"]) == 0
