"""Hand-checkable software fixtures only. No pilot files or scientific runs."""

from dataclasses import replace
from decimal import Decimal
from math import exp
from pathlib import Path

import numpy as np
import pytest

from astronomical_frame_selection.analysis import sharpness as s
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

CATALOG = MetricCatalog(s.SHARPNESS)
SELECTION = {d.implementation_id: {} for d in s.SHARPNESS}
PILOT_PLAN = CATALOG.resolve(SELECTION)
# Isolate local arithmetic on tiny arrays. Boundary tests use the unmodified catalog.
PLAN = MetricCatalog(replace(d, check_support=None) for d in s.SHARPNESS).resolve(
    SELECTION
)
DETAIL = Region("test", RegionPurpose.DETAIL, 1, 2, 6, 5)
STACK = RegistryStack(
    StackId(RecordingId("test", "s", "r"), "p"),
    Decimal(50),
    "unused.tif",
    Path("unused.tif"),
    None,
    None,
    {},
)


def test_weighted_stored_codes():
    rgb = np.eye(3, dtype=np.float64) * 65535
    np.testing.assert_allclose(
        s.intensity(rgb), [13932.741, 46870.632, 4731.627], rtol=0, atol=1e-10
    )


def test_impulse_in_offset_roi():
    pixels = np.full((8, 8, 3), 65535, dtype=np.uint16)
    pixels[2:7, 1:7] = 0
    pixels[4, 3] = 100
    before = pixels.copy()
    noise = Region("other", RegionPurpose.ON_OBJECT_NOISE, 0, 0, 5, 5)
    variance, gradient = measure_stack(STACK, pixels, [noise, DETAIL], PLAN)
    # Only two centers. Signed Laplacians -400 and +100 have mean -150.
    np.testing.assert_allclose(
        s.laplacian(pixels[2:7, 1:7, 0].astype(float)),
        [[-400, 100]],
        atol=1e-9,
        rtol=1e-10,
    )
    assert variance.outcome == pytest.approx(62500, abs=1e-8, rel=1e-10)
    # At the second center only the left Sobel column sees the blurred impulse.
    a = exp(-2)
    dx = -100 * (2 + 2 * a) / (8 * (1 + 2 * a) ** 2)
    assert gradient.outcome == pytest.approx(dx**2 / 2, abs=1e-8, rel=1e-10)
    assert (variance.unit, gradient.unit) == ("code^2/px^4", "code^2/px^2")
    assert variance.roi_id == gradient.roi_id == "test"
    assert variance.metric_id != gradient.metric_id
    np.testing.assert_array_equal(pixels, before)


@pytest.mark.parametrize("height,width", [(5, 5), (16, 14), (12, 10)])
def test_support_and_orientation(height, width):
    y, x = np.indices((height, width), dtype=float)
    values = 100 + 3 * x - 4 * y
    blurred = s.smooth(values, s.gaussian_weights())
    np.testing.assert_allclose(blurred, values[1:-1, 1:-1], atol=1e-10, rtol=1e-12)
    gx, gy = s.sobel(blurred)
    response = s.laplacian(values)
    assert gx.shape == gy.shape == response.shape == (height - 4, width - 4)
    np.testing.assert_allclose(gx, 3, atol=1e-9, rtol=1e-10)
    np.testing.assert_allclose(gy, -4, atol=1e-9, rtol=1e-10)
    np.testing.assert_array_equal(response, 0)


def test_valid_zero_and_insufficient_support():
    pixels = np.full((8, 8, 3), 65535, dtype=np.uint16)
    small = Region("small", RegionPurpose.DETAIL, 0, 0, 4, 5)
    assert [m.outcome for m in measure_stack(STACK, pixels, [DETAIL], PLAN)] == [0, 0]
    for m in measure_stack(STACK, pixels, [small], PLAN):
        assert m.outcome.code == "incomplete_support"


def test_reject_parameter_changes():
    for definition in s.SHARPNESS:
        assert definition.scientific_outcome == "detail_sharpness"
        for name in definition.defaults:
            with pytest.raises(ConfigurationError):
                CATALOG.resolve({definition.implementation_id: {name: False}})


def test_invalid_derivative_preserves_other_result(monkeypatch):
    monkeypatch.setattr(
        s, "sobel", lambda _: (np.array([[0.0, np.nan]]), np.zeros((1, 2)))
    )
    variance, gradient = measure_stack(
        STACK, np.zeros((8, 8, 3), dtype=np.uint16), [DETAIL], PLAN
    )
    assert variance.outcome == 0
    assert gradient.outcome.code == "non_finite_intermediate"
    assert "Gx at (4, 4)" in gradient.outcome.explanation


JUPITER = RecordingId("jupiter", "night-20261114", "DSCF5602")
SATURN = RecordingId("saturn", "night-20261114", "DSCF5574")
J_ROI = Region("detail", RegionPurpose.DETAIL, 220, 216, 14, 16)
S_ROI = Region("detail", RegionPurpose.DETAIL, 229, 215, 10, 12)


@pytest.mark.parametrize(
    "identity,roi,xs,ys",
    [
        (JUPITER, J_ROI, range(222, 232), range(218, 230)),
        (SATURN, S_ROI, range(231, 237), range(217, 225)),
    ],
)
def test_exact_support_and_routing(identity, roi, xs, ys):
    assert list(s.response_centers(roi)) == [(x, y) for y in ys for x in xs]
    stack = replace(STACK, id=StackId(identity, "fixture"))
    pixels = np.zeros((448, 448, 3), dtype=np.uint16)
    noise = Region("noise", RegionPurpose.ON_OBJECT_NOISE, 10, 20, 8, 8)
    rows = measure_stack(stack, pixels, [noise, roi], PILOT_PLAN)
    assert [(m.roi_id, m.outcome) for m in rows] == [("detail", 0)] * 2
    for wrong in [
        replace(roi, x=roi.x + 1),
        replace(roi, y=roi.y - 1),
        replace(roi, width=roi.height, height=roi.width),
        replace(roi, width=roi.width - 1),
    ]:
        for m in measure_stack(stack, pixels, [wrong], PILOT_PLAN):
            assert m.outcome.code == "incomplete_support"
            assert "First difference" in m.outcome.explanation
    failure = s.check_support(identity, [replace(roi, x=roi.x + 1)])
    assert (
        f"expected {(xs.start, ys.start)}, got {(xs.start + 1, ys.start)}"
        in failure.explanation
    )


@pytest.mark.parametrize(
    "identity,regions,code",
    [
        (SATURN, [J_ROI], "incomplete_support"),
        (JUPITER, [S_ROI], "incomplete_support"),
        (replace(JUPITER, session_id="other"), [J_ROI], "incomplete_support"),
        (replace(SATURN, object_id="jupiter"), [S_ROI], "incomplete_support"),
        (SATURN, [replace(S_ROI, region_id="other")], "incomplete_support"),
        (JUPITER, [J_ROI, DETAIL], "incomplete_support"),
        (
            JUPITER,
            [replace(J_ROI, purpose=RegionPurpose.ON_OBJECT_NOISE)],
            "missing_roi",
        ),
        (SATURN, [replace(S_ROI, x=447)], "roi_out_of_bounds"),
    ],
)
def test_bad_support_prevents_arithmetic(identity, regions, code, monkeypatch):
    monkeypatch.setattr(s, "intensity", lambda _: pytest.fail("unexpected arithmetic"))
    stack = replace(STACK, id=StackId(identity, "fixture"))
    rows = measure_stack(
        stack, np.zeros((448, 448, 3), dtype=np.uint16), regions, PILOT_PLAN
    )
    assert len(rows) == 2 * len(regions)
    assert all(m.outcome.code == code and m.stack == stack.id for m in rows)


def test_existing_failure_has_priority():
    reason = Reason("unverified_roi", "Review changed.")
    rows = list(
        iter_measurements(
            STACK,
            np.zeros((8, 8, 3), dtype=np.uint16),
            [DETAIL],
            PILOT_PLAN,
            roi_unavailable=reason,
        )
    )
    assert [m.outcome for m in rows] == [reason, reason]


@pytest.mark.parametrize(
    "stage,output,affected,expected,label",
    [
        (
            "intensity",
            np.full((5, 6), np.nan),
            (0, 1),
            "non_finite_intermediate",
            "Intensity at (1, 2)",
        ),
        ("intensity", np.zeros((6, 5)), (0, 1), "incomplete_support", "Intensity"),
        ("laplacian", np.zeros((1, 1)), (0,), "incomplete_support", "Laplacian"),
        (
            "laplacian",
            np.array([[np.inf, 0.0]]),
            (0,),
            "non_finite_intermediate",
            "Laplacian at (3, 4)",
        ),
        (
            "laplacian",
            np.array([[1e308, 1e308]]),
            (0,),
            "non_finite_intermediate",
            "Mean Laplacian",
        ),
        (
            "laplacian",
            np.array([[1e200, -1e200]]),
            (0,),
            "non_finite_intermediate",
            "Squared deviation",
        ),
        (
            "gaussian_weights",
            np.full((3, 3), np.nan),
            (1,),
            "non_finite_intermediate",
            "Gaussian weights at offset (-1, -1)",
        ),
        (
            "gaussian_weights",
            np.ones((1, 3)),
            (1,),
            "incomplete_support",
            "Gaussian weights",
        ),
        (
            "smooth",
            np.full((3, 4), -np.inf),
            (1,),
            "non_finite_intermediate",
            "Gaussian smoothing at (2, 3)",
        ),
        ("smooth", np.zeros((2, 4)), (1,), "incomplete_support", "Gaussian smoothing"),
        (
            "sobel",
            (np.zeros((1, 2)), np.zeros((2, 1))),
            (1,),
            "incomplete_support",
            "Gy",
        ),
        (
            "sobel",
            (np.zeros((1, 2)), np.full((1, 2), np.nan)),
            (1,),
            "non_finite_intermediate",
            "Gy at (3, 4)",
        ),
        (
            "sobel",
            (np.full((1, 2), 1e200), np.zeros((1, 2))),
            (1,),
            "non_finite_intermediate",
            "Gradient energy",
        ),
    ],
)
def test_intermediate_failure(monkeypatch, stage, output, affected, expected, label):
    monkeypatch.setattr(s, stage, lambda *args: output)
    with np.errstate(over="ignore"):
        rows = measure_stack(
            STACK, np.zeros((8, 8, 3), dtype=np.uint16), [DETAIL], PLAN
        )
    for index, row in enumerate(rows):
        if index in affected:
            assert row.outcome.code == expected
            assert label in row.outcome.explanation
        else:
            assert row.outcome == 0


@pytest.mark.parametrize("value", [-1.0, np.nan, np.inf, -np.inf])
def test_final_score_failure(value):
    definition = s._candidate("fixture", "code", {}, lambda *_: value)
    plan = MetricCatalog([definition]).resolve({"fixture": {}})
    stack = replace(STACK, id=StackId(JUPITER, "fixture"))
    (row,) = measure_stack(
        stack, np.zeros((448, 448, 3), dtype=np.uint16), [J_ROI], plan
    )
    if value == -1:
        assert row.outcome.code == "negative_sharpness"
        assert all(t in row.outcome.explanation for t in ("fixture", "detail", "-1.0"))
    else:
        assert row.outcome.code == "non_finite_result"


def test_unexpected_error_propagates(monkeypatch):
    def broken(values):
        raise ValueError("unexpected defect")

    monkeypatch.setattr(s, "laplacian", broken)
    with pytest.raises(ValueError, match="unexpected defect"):
        measure_stack(STACK, np.zeros((8, 8, 3), dtype=np.uint16), [DETAIL], PLAN)


def test_signed_changes_and_failed_reference():
    reference = replace(
        STACK, id=StackId(STACK.id.recording, "ref"), retained_percent=Decimal(100)
    )
    recording = RegistryRecording(
        STACK.id.recording, DatasetRole.PILOT, (STACK, reference), {}, None
    )
    pixels = np.zeros((8, 8, 3), dtype=np.uint16)
    tested = measure_stack(STACK, pixels, [DETAIL], PLAN)
    pixels[4, 3] = 65535
    baseline = measure_stack(reference, pixels, [DETAIL], PLAN)
    reason = Reason("incomplete_support", "Missing response.")
    rows = compare_recording(
        recording, (*tested, baseline[0], replace(baseline[1], outcome=reason)), True
    )
    assert rows[0].difference == pytest.approx(-6.25 * 65535**2)
    assert rows[1].difference == reason
    assert rows[1].tested.outcome == 0
    assert (
        compare_recording(recording, tested, True)[0].difference.code
        == "reference_unavailable"
    )
