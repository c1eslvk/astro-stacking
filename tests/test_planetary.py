"""Synthetic fixtures only. No observation archive or external runner required."""

import json
from dataclasses import replace
from pathlib import Path
from threading import Event

import numpy as np
import pytest
import tifffile
from test_cli import invoke

from astronomical_frame_selection import runs, workflow
from astronomical_frame_selection.analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
)
from astronomical_frame_selection.analysis.planetary import (
    NOISE_ID,
    PARETO,
    PLANETARY,
    SHARPNESS_ID,
)
from astronomical_frame_selection.storage.inspection import inspect_recording_inputs
from astronomical_frame_selection.storage.registry import read_registry, resolve_scope
from astronomical_frame_selection.verification import planetary_scalar

SELECTION = {SHARPNESS_ID: {}, NOISE_ID: {}}


def planet_fixture(
    root: Path,
    target="jupiter",
    role="main",
    *,
    width=None,
    noise_x=21,
    color=False,
    reviewed=True,
    missing_ref=False,
) -> Path:
    root.mkdir(exist_ok=True)
    percentages = [5, 10, 25, 50, 75, 100]
    w, h = (10, 12) if target == "saturn" else (14, 16)
    regions = [
        dict(region_id="disk", purpose="detail", x=2, y=3, width=width or w, height=h),
        dict(
            region_id="flat",
            purpose="on_object_noise",
            x=noise_x,
            y=5,
            width=8,
            height=8,
        ),
    ]
    stacks = []
    rng = np.random.default_rng(42)
    for p in reversed(percentages):
        if p == 100 and missing_ref:
            continue
        path = root / f"{p}.tif"
        y, x = np.indices((30, 40))
        k = 1 if p == 100 else 2
        plane = 1000 + p + k * (3 * x + 4 * y)
        y, x = np.indices((8, 8))
        plane[5:13, 21:29] = (
            10000
            + 7 * x
            + 31 * y
            + 3 * x * x
            + 5 * x * y
            + 2 * y * y
            + (100 - p) * (x % 2)
        )
        pixels = np.repeat(plane[:, :, None], 3, axis=2).astype(np.uint16)
        if color:
            pixels = rng.integers(0, 65536, pixels.shape, dtype=np.uint16)
            pixels[6, 22] = [0, 65535, 0]
        tifffile.imwrite(path, pixels, photometric="rgb")
        stacks.append(dict(stack_id=str(p), retained_percent=p, path=path.name))
    roi = dict(basis_stack_id="25", source_width=40, source_height=30, regions=regions)
    recording = dict(recording_id="capture", dataset_role=role, stacks=stacks, roi=roi)
    session = dict(session_id="synthetic", recordings=[recording])
    doc = dict(
        format_version=1,
        study_settings=dict(expected_percentages={role: percentages}),
        objects=[dict(object_id=target, sessions=[session])],
    )
    path = root / "experiment.json"
    path.write_text(json.dumps(doc))
    registry = read_registry(path)
    (rec,) = resolve_scope(registry, all_recordings=True)
    check = inspect_recording_inputs(registry, rec)
    if reviewed:
        roi["verification"] = dict(
            status="verified",
            scope_sha256=check.review_scope_sha256,
            reviewed_stack_ids=[h.stack.id.stack_id for h in check.headers],
        )
        path.write_text(json.dumps(doc))
    return path


def analyze(path):
    (record,) = workflow.analyze(
        path, MetricCatalog(PLANETARY), SELECTION, pareto=PARETO
    ).recordings
    return record


@pytest.mark.parametrize("target,count", [("jupiter", 120), ("saturn", 48)])
def test_ramp_and_quadratic(target, count, tmp_path):
    record = analyze(planet_fixture(tmp_path, target))
    assert len(record.verification) == len(record.measurements) == 12
    assert all(e.eligible for e in record.eligibility)
    assert record.membership
    for v in record.verification:
        assert v.failure is None
        ref = v.stack.stack_id == "100"
        if v.metric_id == SHARPNESS_ID:
            assert v.primary == pytest.approx(25 if ref else 100)
            assert v.independent_delta == pytest.approx(0 if ref else 75)
            assert v.stages["gx"].count == v.stages["gy"].count == count
        else:
            assert v.stages["residual"].count == 64
            assert len(v.components_code_squared) == 6
            assert v.primary < 1e-9 if ref else v.primary > 1
        assert v.stages["change"].max_fraction_of_limit <= 1


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"target": "moon"}, "unsupported_target"),
        ({"role": "pilot"}, "unsupported_role"),
        ({"noise_x": 10}, "overlapping_roi"),
        ({"reviewed": False}, "unverified_roi"),
    ],
)
def test_refuse_unsupported_inputs(tmp_path, kwargs, code):
    record = analyze(planet_fixture(tmp_path, **kwargs))
    assert len(record.measurements) == 12
    assert {m.outcome.code for m in record.measurements} == {code}
    assert not record.verification and not record.membership


def test_wrong_detail_size_preserves_noise(tmp_path):
    record = analyze(planet_fixture(tmp_path, width=13))
    assert len(record.verification) == 6
    assert all(c.metric_id == NOISE_ID and not c.failure for c in record.verification)
    assert all(
        m.outcome.code == "incomplete_support"
        for m in record.measurements
        if not m.available
    )
    assert not record.membership


def test_missing_reference_keeps_only_absolute_values(tmp_path):
    record = analyze(planet_fixture(tmp_path, missing_ref=True))
    assert len(record.verification) == 10
    assert all(c.independent_delta is None for c in record.verification)
    assert not record.membership


def test_parameters_are_fixed():
    with pytest.raises(ConfigurationError):
        MetricCatalog(PLANETARY).resolve({SHARPNESS_ID: {"sigma_px": 1.0}})


@pytest.mark.parametrize("stage", ["score", "residual", "components"])
def test_failed_cross_check_excludes_value_and_front(tmp_path, monkeypatch, stage):
    original = planetary_scalar.noise

    def corrupt(patch):
        result = original(patch)
        if stage == "score":
            result["score"] += 1
        elif stage == "components":
            result["components"][0] += 1
        else:
            result["residual"][0][0] += 1
        return result

    monkeypatch.setattr(planetary_scalar, "noise", corrupt)
    record = analyze(planet_fixture(tmp_path))
    assert not record.membership
    assert sum(c.failure is not None for c in record.verification) == 6
    for m in record.measurements:
        if m.metric_id == NOISE_ID:
            assert m.outcome.code == "verification_failed"
        else:
            assert m.available


def test_incorrect_change_blocked_before_summary(tmp_path, monkeypatch):
    original = workflow.compare_recording

    def corrupt(*args):
        return tuple(
            replace(row, difference=-row.difference)
            if row.tested.retained_percent == 25
            else row
            for row in original(*args)
        )

    monkeypatch.setattr(workflow, "compare_recording", corrupt)
    record = analyze(planet_fixture(tmp_path))
    assert not record.membership
    assert all(m.available for m in record.measurements)
    assert [
        r.difference.code for r in record.comparisons if r.tested.retained_percent == 25
    ] == ["verification_failed"] * 2
    # Eligibility allows other verified changes to contribute to summaries.
    assert record.eligibility[1].eligible
    assert all(
        c.failure is None for c in record.verification if c.stack.stack_id != "25"
    )


def test_cancel_before_check(tmp_path):
    cancel = Event()

    def stop(event):
        if event.stage == "verify":
            cancel.set()

    run = workflow.analyze(
        planet_fixture(tmp_path),
        MetricCatalog(PLANETARY),
        SELECTION,
        pareto=PARETO,
        progress=stop,
        cancel=cancel,
    )
    assert run.stopped_at.stage == "verify"
    assert not run.recordings[0].measurements


def test_cli_color_and_evidence(tmp_path):
    path = planet_fixture(tmp_path, color=True)
    result = invoke(
        tmp_path, "analyze", "--profile", "planetary", "--registry", path, "--all"
    )
    assert result.returncode == 0, result.stderr
    saved = runs.read_run(Path(result.stdout.strip()))
    diag = saved["diagnostics"]
    assert diag["verified_scores"] == diag["verified_changes"] == 12
    assert diag["verification_failures"] == 0
    assert saved["settings"]["verification"]
    assert len(saved["recordings"][0]["verification"]) == 12
    assert len(saved["tables"]["measurements"]) == 12


@pytest.mark.parametrize("direction", range(5))
def test_directional_noise_and_square_symmetries(direction):
    y, x = np.indices((8, 8))
    shading = 10000 + 7 * x + 31 * y + 3 * x * x + 5 * x * y + 2 * y * y
    pattern = 100 * (x % 2, y % 2, (x + y) % 3, (x - y) % 3, (x // 2) % 2)[direction]

    def score(plane):
        pixels = np.repeat(plane[:, :, None], 3, axis=2).astype(float)
        value = PLANETARY[1].function(pixels, None, {}).score
        assert value == pytest.approx(planetary_scalar.noise(pixels)["score"], abs=1e-9)
        return value

    expected = score(pattern)
    assert expected > 1
    for angle in range(4):
        for plane in (pattern, pattern.T):
            assert score(np.rot90(shading + plane, angle)) == pytest.approx(
                expected, abs=1e-9
            )


def test_dark_and_rgb_channels():
    for definition, shape in zip(PLANETARY, [(16, 14, 3), (8, 8, 3)], strict=True):
        assert definition.function(np.zeros(shape), None, {}).score == 0
    patch = np.zeros((8, 8, 3))
    patch[0, :3] = np.eye(3) * 10000
    np.testing.assert_allclose(
        PLANETARY[1].function(patch, None, {}).stages["patch"][0, :3], [2126, 7152, 722]
    )


def test_mixed_registry_separates_targets(tmp_path):
    path = planet_fixture(tmp_path)
    moon = planet_fixture(tmp_path / "moon", "moon")
    doc = json.loads(path.read_text())
    target = json.loads(moon.read_text())["objects"][0]
    for stack in target["sessions"][0]["recordings"][0]["stacks"]:
        stack["path"] = "moon/" + stack["path"]
    doc["objects"].append(target)
    path.write_text(json.dumps(doc))
    planet, lunar = workflow.analyze(
        path, MetricCatalog(PLANETARY), SELECTION, pareto=PARETO
    ).recordings
    assert len(planet.verification) == 12 and planet.membership
    assert not lunar.verification and not lunar.membership


def test_cli_preserves_failed_check(tmp_path, monkeypatch, capsys):
    from astronomical_frame_selection import cli

    path = planet_fixture(tmp_path)

    def invalid(patch):
        raise ArithmeticError("invalid pair count")

    monkeypatch.setattr(planetary_scalar, "noise", invalid)
    code = cli.main(
        [
            "analyze",
            "--profile",
            "planetary",
            "--registry",
            str(path),
            "--all",
            "--output-root",
            str(tmp_path / "out"),
        ]
    )
    capture = capsys.readouterr()
    assert code == 1 and "invalid pair count" in capture.err
    saved = runs.read_run(Path(capture.out.strip()))
    assert saved["diagnostics"]["verification_failures"] == 6
    assert saved["diagnostics"]["verified_scores"] == 6
    assert not saved["tables"]["pareto"]
    assert all(
        row["value"] is None
        for row in saved["tables"]["measurements"]
        if row["metric_id"] == NOISE_ID
    )


def test_cli_explains_excluded_object(tmp_path):
    path = planet_fixture(tmp_path, "moon")
    result = invoke(
        tmp_path, "analyze", "--profile", "planetary", "--registry", path, "--all"
    )
    assert result.returncode == 0
    assert (
        "unsupported_target" in result.stderr and "verified_scores=0" in result.stderr
    )
