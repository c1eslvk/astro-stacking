"""Hand-derived software checks only. No scientific inputs or analysis runs."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from math import inf, nextafter, sqrt
from pathlib import Path

import numpy as np
import pytest

from astronomical_frame_selection.analysis import noise
from astronomical_frame_selection.analysis.comparisons import compare_recording
from astronomical_frame_selection.analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
    iter_measurements,
    measure_stack,
)
from astronomical_frame_selection.domain import (
    DatasetRole,
    Reason,
    RecordingId,
    Region,
    RegionPurpose,
    RegistryRecording,
    RegistryStack,
    StackId,
)
from astronomical_frame_selection.verification import checks, pilot
from astronomical_frame_selection.verification import noise as scalar

J = RecordingId("jupiter", "night-20261114", "DSCF5602")
S = RecordingId("saturn", "night-20261114", "DSCF5574")
ROI = Region("noise", RegionPurpose.ON_OBJECT_NOISE, 210, 221, 8, 8)
STACK = RegistryStack(
    StackId(J, "test"), Decimal(50), "unused", Path("unused"), None, None, {}
)
PLAN = MetricCatalog(noise.NOISE).resolve({noise.PLANE: {}, noise.HAAR: {}})


@pytest.fixture
def pixels():
    return np.zeros((448, 448, 3), dtype=np.uint16)


@pytest.mark.parametrize("identity,left,top", [(J, 210, 221), (S, 221, 220)])
def test_hand_values_and_independent_trace(identity, left, top, pixels, monkeypatch):
    stack = replace(STACK, id=StackId(identity, "test"))
    roi = replace(ROI, x=left, y=top)
    rectangle = (left, top, 8, 8)
    y, x = np.indices((8, 8))
    # Each signed checkerboard is orthogonal to the intercept and both slopes.
    amplitude = 4 * (y // 2) + x // 2 - 5
    patch = 100 + 2 * x - 4 * y + amplitude * (-1) ** (x + y)
    pixels.fill(65535)
    pixels[top : top + 8, left : left + 8] = patch[..., None]
    detail = Region("detail", RegionPurpose.DETAIL, 0, 0, 8, 8)
    rows = measure_stack(stack, pixels, [detail, roi], PLAN)
    assert [(r.roi_id, r.unit) for r in rows] == [("noise", "code")] * 2
    rss = 4 * sum(n * n for n in range(-5, 11))
    assert [r.outcome for r in rows] == pytest.approx(
        [sqrt(rss / 61), 8 / 0.6744897501960817]
    )
    production = {
        m: checks.replay_noise(pixels, roi, m) for m in pilot.NOISE_CANDIDATES
    }
    monkeypatch.setattr(noise, "intensity", lambda _: pytest.fail("shared calculation"))
    trace = scalar.calculate(pixels, rectangle)
    assert trace.scalars == pytest.approx(
        dict(intercept=93, slope_x=2, slope_y=-4, rss=rss, hh_median=5, mad=8)
    )
    assert list(trace.stages["hh"].values()) == pytest.approx(list(range(-10, 22, 2)))
    report = checks.Checks(noise=True)
    for m, (_, stages) in pilot.NOISE_CANDIDATES.items():
        report.planes({}, production[m], trace, stages, rectangle)
        assert trace.scores[m] == pytest.approx(production[m].scores[m])
    assert not any(row["finding"] for row in report.rows)
    trace.samples[left, top] = (1, 2, 3)
    report.planes({}, production[noise.HAAR], trace, (), rectangle)
    assert [(r["stage"], r["coordinate"]) for r in report.rows if r["finding"]] == [
        ("samples", (left, top))
    ]


def test_weighted_codes_zero_mad_and_signed_changes(pixels):
    tested = measure_stack(STACK, pixels, [ROI], PLAN)
    assert [m.outcome for m in tested] == [0, 0]
    ref = replace(STACK, id=StackId(J, "ref"), retained_percent=Decimal(100))
    pixels[221, 210] = (65535, 1, 7)
    baseline = measure_stack(ref, pixels, [ROI], PLAN)
    expected = 0.2126 * 65535 + 0.7152 + 0.0722 * 7
    trace = checks.replay_noise(pixels, ROI, noise.HAAR)
    assert trace.stages["intensity"][210, 221] == expected
    assert trace.stages["hh"][210, 221] == expected / 2
    assert baseline[0].outcome > 0 and baseline[1].outcome == 0
    recording = RegistryRecording(J, DatasetRole.PILOT, (STACK, ref), {}, None)
    failure = Reason("negative_noise", "fixture")
    rows = compare_recording(
        recording, (*tested, baseline[0], replace(baseline[1], outcome=failure)), True
    )
    assert rows[0].difference == -baseline[0].outcome
    assert rows[1].difference == failure
    assert (
        compare_recording(recording, tested, True)[0].difference.code
        == "reference_unavailable"
    )


@pytest.mark.parametrize(
    "regions,code",
    [
        ([], "missing_roi"),
        ([replace(ROI, purpose=RegionPurpose.BACKGROUND_NOISE)], "missing_roi"),
        ([replace(ROI, region_id="other")], "incomplete_support"),
        ([replace(ROI, x=211)], "incomplete_support"),
        ([replace(ROI, width=4, height=16)], "incomplete_support"),
        ([ROI, replace(ROI, region_id="extra")], "incomplete_support"),
        ([replace(ROI, y=445)], "roi_out_of_bounds"),
    ],
)
def test_invalid_support(regions, code, pixels):
    rows = measure_stack(STACK, pixels, regions, PLAN)
    assert len(rows) == 2 * max(1, len(regions))
    assert all(r.outcome.code == code for r in rows)


def test_geometry_and_earliest_failure(pixels):
    assert all(
        r.outcome.code == "incompatible_geometry"
        for r in measure_stack(STACK, pixels[:-1], [ROI], PLAN)
    )
    reason = Reason("unverified_roi", "fixture")
    assert all(
        r.outcome == reason
        for r in iter_measurements(STACK, pixels, [], PLAN, roi_unavailable=reason)
    )
    assert noise.check_support(S, [ROI]).code == "incomplete_support"
    for metric in noise.NOISE:
        for name, value in metric.defaults.items():
            with pytest.raises(ConfigurationError):
                MetricCatalog(noise.NOISE).resolve(
                    {metric.implementation_id: {name: value + 1}}
                )


@pytest.mark.parametrize(
    "value,code",
    [
        (-1e-14, "negative_noise"),
        (inf, "non_finite_result"),
        (np.nan, "non_finite_result"),
    ],
)
def test_candidate_failure_scope(value, code, pixels, monkeypatch):
    monkeypatch.setattr(noise, "_plane", lambda *_: value)
    a, b = measure_stack(STACK, pixels, [ROI], PLAN)
    assert a.outcome.code == code and noise.PLANE in a.outcome.explanation
    assert b.outcome == 0
    assert scalar._score(value) == code


def test_intermediate_errors(pixels, monkeypatch):
    monkeypatch.setattr(noise.np, "median", lambda _: np.nan)
    a, b = measure_stack(STACK, pixels, [ROI], PLAN)
    assert a.outcome == 0 and b.outcome.code == "non_finite_intermediate"
    assert "hh_median" in b.outcome.explanation
    monkeypatch.setattr(noise, "intensity", lambda _: np.full((8, 8), np.inf))
    for row in measure_stack(STACK, pixels, [ROI], PLAN):
        assert row.outcome.code == "non_finite_intermediate"
        assert "(210, 221)" in row.outcome.explanation
    monkeypatch.setattr(noise, "intensity", lambda _: np.zeros((4, 16)))
    assert all(
        row.outcome.code == "incomplete_support"
        for row in measure_stack(STACK, pixels, [ROI], PLAN)
    )


@pytest.mark.parametrize("stage", ["intensity", "residual", "hh", "deviation"])
def test_same_count_shared_shift(stage, pixels):
    rect = (210, 221, 8, 8)
    trace = scalar.calculate(pixels, rect)
    grid = trace.stages[stage]
    grid[218, 221] = grid.pop((210, 221))
    report = checks.Checks(noise=True)
    report.planes({}, trace, trace, (stage,), rect)
    assert [r["stage"] for r in report.rows if r["finding"]] == [
        stage + "_production_support",
        stage + "_scalar_support",
    ]


def test_limits_and_rounding():
    limits = checks.NOISE_LIMITS
    assert limits == {
        "intensity": (1e-10, 1e-12),
        "intercept": (1e-10, 1e-12),
        "rss": (1e-8, 1e-10),
        **{
            k: (1e-9, 1e-10)
            for k in (
                "slope_x",
                "slope_y",
                "residual",
                "hh",
                "hh_median",
                "deviation",
                "mad",
                "score",
            )
        },
    }
    for stage, (absolute, relative) in limits.items():
        c = checks.Checks(noise=True)
        for value in (absolute, nextafter(absolute, inf)):
            c.compare(
                {}, stage, 0.0, value, limit=checks.allowance(stage, 0.0, value, limits)
            )
        assert [r["finding"] for r in c.rows] == [None, "verification_mismatch"]
        assert (
            checks.allowance(stage, -1e8, 1, limits)
            == checks.allowance(stage, 1, -1e8, limits)
            == relative * 1e8
        )
    tiny = 2.0**-55
    assert checks.change_limit(1.0, tiny, 1.0, tiny, limits) == 2 * Fraction(
        1e-9
    ) + 2 * Fraction(tiny)
