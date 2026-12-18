"""Software-only checks. No external registry, analysis run or observational pixels."""

import csv
import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from fractions import Fraction
from math import exp, inf, nextafter
from zipfile import ZipFile

import numpy as np
import pytest

from astronomical_frame_selection.analysis.metrics import MetricCatalog
from astronomical_frame_selection.analysis.noise import NOISE
from astronomical_frame_selection.analysis.sharpness import SHARPNESS
from astronomical_frame_selection.domain import (
    AnalysisPurpose,
    DatasetRole,
    ImageSize,
    Region,
    RegionPurpose,
    Registry,
    RegistryRecording,
    RegistryStack,
    RoiSelection,
    StackId,
)
from astronomical_frame_selection.reporting.tables import COLUMNS, encode, outcome
from astronomical_frame_selection.runs import configuration
from astronomical_frame_selection.storage.inspection import (
    RecordingInspection,
    StackHeader,
)
from astronomical_frame_selection.storage.tiff import StackReadError, TiffHeader
from astronomical_frame_selection.verification import checks, evidence, pilot, scalar
from astronomical_frame_selection.workflow import RunSettings


def test_scalar_hand_values_and_independence(monkeypatch):
    pixels = np.zeros((8, 9, 3), dtype=np.uint16)
    pixels[3, 4] = 100
    region = Region("detail", RegionPurpose.DETAIL, 2, 1, 6, 5)
    production = checks.replay(pixels, region)
    monkeypatch.setattr(
        checks.sharpness, "intensity", lambda _: pytest.fail("shared formula")
    )
    result = scalar.calculate(pixels.tolist(), (2, 1, 6, 5))
    assert result.stages["laplacian"] == pytest.approx({(4, 3): -400, (5, 3): 100})
    assert result.scores[scalar.LAPLACIAN] == pytest.approx(62500)
    w = exp(-2)
    dx = -100 * (2 + 2 * w) / (8 * (1 + 2 * w) ** 2)
    assert result.stages["gx"][5, 3] == pytest.approx(dx)
    assert result.scores[scalar.GRADIENT] == pytest.approx(dx * dx / 2)
    report = checks.Checks()
    report.planes({}, production, result, tuple(checks.UNITS), (2, 1, 6, 5))
    assert not any(row["finding"] for row in report.rows)


def test_scalar_orientation_weights_and_invalid_inputs():
    y, x = np.indices((7, 8))
    rgb = np.zeros((7, 8, 3), dtype=float)
    rgb[:, :, 0] = 100 + 3 * x - 4 * y
    result = scalar.calculate(rgb, (1, 1, 5, 5))
    assert result.stages["gx"][3, 3] == pytest.approx(3 * 0.2126)
    assert result.stages["gy"][3, 3] == pytest.approx(-4 * 0.2126)
    assert result.scores[scalar.LAPLACIAN] == pytest.approx(0)
    assert set(scalar.calculate(rgb, (0, 0, 4, 5)).scores.values()) == {
        "incomplete_support"
    }
    assert set(scalar.calculate(rgb, (4, 4, 5, 5)).scores.values()) == {
        "roi_out_of_bounds"
    }
    rgb[3, 3] = np.nan
    assert set(scalar.calculate(rgb, (0, 0, 5, 5)).scores.values()) == {
        "non_finite_intermediate"
    }


@pytest.mark.parametrize("stage", checks.LIMITS)
def test_inclusive_symmetric_limits(stage):
    a, r = checks.LIMITS[stage]
    c = checks.Checks()
    for b in (a, nextafter(a, inf)):
        c.compare({}, stage, 0.0, b, limit=checks.allowance(stage, 0.0, b))
    assert [row["finding"] for row in c.rows] == [None, "verification_mismatch"]
    assert (
        checks.allowance(stage, -1e8, 1) == checks.allowance(stage, 1, -1e8) == 1e8 * r
    )


def test_subtraction_roundoff_and_cancellation():
    tiny = 2.0**-55
    limit = checks.change_limit(1.0, tiny, 1.0, tiny)
    assert limit == 2 * Fraction(1e-8) + 2 * Fraction(tiny)
    assert checks.change_limit(1.0, 1.0, 1.0, 1.0) == 2 * Fraction(1e-8)


def test_equal_count_shift_and_sign_mismatch():
    c = checks.Checks()
    a = scalar.Calculation({"gx": {(2, 2): 4.0, (3, 2): 1.0}}, {})
    b = scalar.Calculation({"gx": {(2, 2): -4.0, (4, 2): 1.0}}, {})
    c.planes({}, a, b, ("gx",), (0, 0, 6, 5))
    assert [r["coordinate"] for r in c.rows if r["finding"] and r["coordinate"]] == [
        (2, 2),
        (3, 2),
        (4, 2),
    ]


@pytest.fixture
def saved(tmp_path, monkeypatch, request):
    # Hand-built format-1 tables. Stub all external data access and never launch a run.
    noise = getattr(request, "param", None) == "noise"
    candidates = pilot.NOISE_CANDIDATES if noise else pilot.CANDIDATES
    roi_id = "noise" if noise else "detail"
    directory = tmp_path / "analysis" / "fixture"
    directory.mkdir(parents=True)
    env = dict(
        commit="fixture",
        dirty=True,
        python="3.12",
        os="test",
        architecture="fixture",
        versions={"astronomical-frame-selection": "test"},
        lock_sha256=evidence.digest(b"lock"),
    )
    snapshot = evidence.Sources(
        datetime.now(UTC).isoformat(),
        env,
        {"uv.lock": b"lock", "src/example.py": b"fixture"},
    )
    monkeypatch.setattr(pilot, "capture_sources", lambda: snapshot)
    tables = {name: [] for name in COLUMNS}
    records = []
    inspections = {}
    saved_records = []
    size = ImageSize(448, 448)
    for identity, (rectangle, scope) in pilot.SUPPORT.items():
        stacks = []
        for p in (5, 10, 25, 50, 75, 100):
            sid = f"p{p}"
            stacks.append(
                RegistryStack(
                    StackId(identity, sid),
                    p,
                    sid,
                    tmp_path / sid,
                    None,
                    None,
                    {"tiff_sha256": "a" * 64},
                )
            )
            for name, (unit, _) in candidates.items():
                row = dict(
                    run_id="fixture",
                    **asdict(identity),
                    role="pilot",
                    stack_id=sid,
                    percentage=p,
                    metric_id=name,
                    unit=unit,
                    roi_id=roi_id,
                    aggregation_rule=None,
                    **outcome(0.0),
                )
                tables["measurements"].append(row)
                tables["comparisons"].append(dict(row, reference_stack_id="p100"))
        records.append(
            RegistryRecording(identity, DatasetRole.PILOT, tuple(stacks), {}, None)
        )
        region = Region("detail", RegionPurpose.DETAIL, *rectangle)
        if noise:
            region = Region(
                "noise",
                RegionPurpose.ON_OBJECT_NOISE,
                *pilot.NOISE_RECTANGLES[identity],
            )
        roi = RoiSelection("p100", size, (region,))
        headers = tuple(StackHeader(s, TiffHeader(size, "a" * 64)) for s in stacks)
        inspections[identity] = RecordingInspection(headers, (), roi, scope, True)
        saved_records.append(
            dict(
                recording=identity,
                role="pilot",
                inspection=inspections[identity],
                compared=True,
                findings=[],
            )
        )
        for purpose in AnalysisPurpose:
            tables["eligibility"].append(
                dict(
                    run_id="fixture",
                    role="pilot",
                    **asdict(identity),
                    purpose=purpose,
                    eligible=False,
                    exclusions=[],
                )
            )
    registry = Registry(tmp_path / "fixture.json", {}, (), {}, "f" * 64)
    settings = RunSettings(
        registry,
        tuple(pilot.SUPPORT),
        MetricCatalog(NOISE if noise else SHARPNESS).resolve(
            {k: {} for k in candidates}
        ),
        None,
    )
    monkeypatch.setattr(pilot, "prepare_run", lambda *_: (settings, records))
    monkeypatch.setattr(
        pilot, "inspect_recording_inputs", lambda _, rec, **kw: inspections[rec.id]
    )
    monkeypatch.setattr(
        pilot, "decode_tiff", lambda *a, **kw: np.zeros((448, 448, 3), dtype=np.uint16)
    )
    data = dict(
        format_version=1,
        run_id="fixture",
        environment=env,
        settings=configuration(settings),
        recordings=saved_records,
        started_utc=datetime.now(UTC).isoformat(),
        status="complete",
        registry_path=str(registry.path),
        elapsed_seconds=1,
        batch_summarized=True,
        stopped_at=None,
        artifacts=["run.log", *(f"{n}.csv" for n in tables)],
        tables=tables,
    )

    def write():
        (directory / "run.json").write_text(
            json.dumps(data, default=encode), encoding="utf-8"
        )

    write()
    return directory, snapshot, data, write


def test_sidecar_integrity_and_no_overwrite(saved):
    directory, sources, _, _ = saved
    original = (directory / "run.json").read_bytes()
    target = pilot.verify_saved(directory, sources)
    report = json.loads((target / "verification.json").read_text(encoding="utf-8"))
    assert report["status"] == "checks_passed"
    assert len(report["outcomes"]) == 24
    assert report["run_sha256"] == evidence.digest(original)
    assert (directory / "run.json").read_bytes() == original
    for name, value in report["sidecar_sha256"].items():
        assert evidence.digest((target / name).read_bytes()) == value
    with ZipFile(target / "sources.zip") as archive:
        assert {k: archive.read(k) for k in archive.namelist()} == sources.files
    with pytest.raises(FileExistsError):
        pilot.verify_saved(directory, sources)


def test_verify_legacy_inspection_without_warnings(saved):
    directory, sources, _, _ = saved
    path = directory / "run.json"
    legacy = json.loads(path.read_text(encoding="utf-8"))
    for entry in legacy["recordings"]:
        del entry["inspection"]["warnings"]
    path.write_text(json.dumps(legacy), encoding="utf-8")
    target = pilot.verify_saved(directory, sources)
    assert (
        json.loads((target / "verification.json").read_text(encoding="utf-8"))["status"]
        == "checks_passed"
    )


def test_investigation_preserves_mismatches(saved):
    directory, sources, data, write = saved
    data["tables"]["measurements"][0]["value"] = 3.0
    data["tables"]["comparisons"][0]["value"] = -3.0
    data["tables"]["comparisons"][1]["reference_stack_id"] = "foreign"
    data["tables"]["measurements"][2]["roi_id"] = "wrong"
    write()
    target = pilot.verify_saved(directory, sources)
    with (target / "discrepancies.csv").open(encoding="utf-8") as file:
        failures = list(csv.DictReader(file))
    assert {
        "score",
        "replay",
        "subtraction",
        "change",
        "comparison_identity",
        "measurement_rows",
    } <= {r["stage"] for r in failures}
    assert all(r["investigation"] == "pending" for r in failures)
    score = next(r for r in failures if r["stage"] == "score")
    assert (score["production"], score["independent"]) == ("3.0", "0.0")
    assert (
        json.loads((target / "verification.json").read_bytes())["status"] == "withheld"
    )


def test_decode_failure_accounts_for_missing_rows(saved, monkeypatch):
    directory, sources, data, write = saved

    def unreadable(path, **kwargs):
        raise StackReadError(path, "decode_error", "fixture")

    monkeypatch.setattr(pilot, "decode_tiff", unreadable)
    for record in data["recordings"]:
        record["findings"] = [
            dict(
                subject=h.stack.id,
                reason=dict(code="decode_error", explanation="fixture"),
            )
            for h in record["inspection"].headers
        ]
    data["tables"]["measurements"].clear()
    data["tables"]["comparisons"].clear()
    write()
    target = pilot.verify_saved(directory, sources)
    report = json.loads((target / "verification.json").read_bytes())
    assert len(report["outcomes"]) == 24 and report["status"] == "withheld"
    assert all(
        r["production"] == r["independent"] == "decode_error"
        for r in report["outcomes"]
    )
    assert not any(row["finding"] for row in report["checks"])


def test_source_drift_blocks_publication(saved):
    directory, sources, _, _ = saved
    with pytest.raises(ValueError, match="changed"):
        pilot.verify_saved(directory, replace(sources, files={"changed": b"changed"}))
    assert not (directory.parent.parent / "verification").exists()


def test_signed_change_requires_matching_reference():
    c = checks.Checks()
    rows = []
    items = []
    for sid, percentage, score, change in (("x", 5, 2.0, -3.0), ("ref", 100, 5.0, 0.0)):
        key = dict(stack_id=sid, metric_id=scalar.GRADIENT, percentage=percentage)
        rows.append(
            dict(
                **key,
                role="pilot",
                unit="code^2/px^2",
                aggregation_rule=None,
                reference_stack_id="ref",
                **outcome(change),
            )
        )
        items.append(dict(key=key, absent=False, production=score, independent=score))
    pilot._changes(c, {"tables": {"comparisons": rows}}, items, "ref")
    assert not any(row["finding"] for row in c.rows)
    assert [row["production"] for row in c.rows if row["stage"] == "change"] == [
        -3.0,
        0.0,
    ]


def test_numerical_change_tiny_negative_score_and_source_link(saved):
    directory, sources, data, write = saved
    data["tables"]["measurements"][0]["value"] = -1e-14
    write()
    report = json.loads(
        (pilot.verify_saved(directory, sources) / "verification.json").read_bytes()
    )
    assert report["status"] == "withheld"
    assert any(r["stage"] == "validity" and r["finding"] for r in report["checks"])


def test_late_capture_rejected(saved):
    directory, sources, _, _ = saved
    with pytest.raises(ValueError, match="pre-run"):
        pilot.verify_saved(
            directory, replace(sources, captured_utc="2999-01-01T00:00:00+00:00")
        )


@pytest.mark.parametrize("grid", [{}, {(3, 2): 1.0}, {(2, 2): inf}])
def test_shared_trace_defect_cannot_pass(grid):
    report = checks.Checks()
    trace = scalar.Calculation({"gx": grid}, {})
    report.planes({}, trace, trace, ("gx",), (0, 0, 5, 5))
    assert any(r["finding"] == "verification_mismatch" for r in report.rows)


def test_settings_are_type_exact_even_inside_nested_records(saved):
    directory, sources, data, write = saved
    data["settings"]["metrics"][0]["parameters"]["ddof"] = False
    write()
    report = json.loads(
        (pilot.verify_saved(directory, sources) / "verification.json").read_bytes()
    )
    assert report["status"] == "withheld"
    assert any(r["stage"] == "settings" and r["finding"] for r in report["checks"])


def test_operator_coefficients_at_every_offset():
    # Recover the linear operator coefficients one input position at a time.
    lap = ((0, 1, 0), (1, -4, 1), (0, 1, 0))
    dx = ((-1, 0, 1), (-2, 0, 2), (-1, 0, 1))
    for row in range(3):
        for col in range(3):
            values = np.zeros((5, 5))
            values[1 + row, 1 + col] = 1.0
            gx, gy = checks.sharpness.sobel(values[1:4, 1:4])
            assert gx.item() == dx[row][col] / 8
            assert gy.item() == dx[col][row] / 8
            assert checks.sharpness.laplacian(values).item() == lap[row][col]


def test_documented_limits_are_fixed():
    assert checks.LIMITS == {
        "gaussian": (1e-15, 1e-12),
        "intensity": (1e-10, 1e-12),
        "smoothed": (1e-10, 1e-12),
        "laplacian": (1e-9, 1e-10),
        "gx": (1e-9, 1e-10),
        "gy": (1e-9, 1e-10),
        "score": (1e-8, 1e-10),
    }


@pytest.mark.parametrize("saved", ["noise"], indirect=True)
@pytest.mark.parametrize("mismatch", [False, True])
def test_noise_evidence(saved, mismatch):
    directory, sources, data, write = saved
    if mismatch:
        data["tables"]["measurements"][0]["value"] = 4e-9
        write()
    original = (directory / "run.json").read_bytes()
    target = pilot.verify_noise_saved(directory, sources)
    report = json.loads((target / "verification.json").read_bytes())
    assert report["limits"] == {k: list(v) for k, v in checks.NOISE_LIMITS.items()}
    assert len(report["outcomes"]) == 24
    assert (directory / "run.json").read_bytes() == original
    rows = report["checks"]
    assert {row["rule"] for row in rows} == {"exact", "D63"}
    for row in rows:
        if row["stage"] == "change":
            assert Fraction(**row["limit"]) == 2 * Fraction(1e-9)
    for stage, count in (
        ("samples", 24 * 64),
        ("residual", 12 * 64),
        ("hh", 12 * 16),
        ("change", 24),
    ):
        assert sum(r["stage"] == stage for r in rows) == count
    if mismatch:
        assert report["status"] == "withheld"
        assert report["outcomes"][0]["production"] == 4e-9
        assert any(
            r["stage"] == "score"
            and r["finding"] == "verification_mismatch"
            and r["investigation"] == "pending"
            for r in rows
        )
    else:
        assert report["status"] == "checks_passed"
    with pytest.raises(FileExistsError):
        pilot.verify_noise_saved(directory, sources)
