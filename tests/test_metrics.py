from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
import tifffile

from astronomical_frame_selection.analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
    MetricDefinition,
    Parameters,
    measure_stack,
)
from astronomical_frame_selection.domain import (
    Reason,
    RecordingId,
    Region,
    RegionPurpose,
    RegistryStack,
    StackId,
)
from astronomical_frame_selection.storage.tiff import decode_tiff


def validate_channel(params: Parameters) -> None:
    if type(params["channel"]) is not int or params["channel"] not in range(3):
        raise ValueError("channel must be 0, 1 or 2")


def difference(pixels, region, params):
    assert pixels.dtype == np.float64 and not pixels.flags.writeable
    channel = params["channel"]
    return pixels[-1, -1, channel] - pixels[0, 0, channel]


DETAIL = MetricDefinition(
    "test.delta",
    "test endpoint change",
    "count",
    RegionPurpose.DETAIL,
    difference,
    {"channel": 0},
    validate_channel,
)


@pytest.fixture
def stack(tmp_path: Path) -> RegistryStack:
    return RegistryStack(
        StackId(RecordingId("moon", "s", "r"), "p"),
        Decimal("99.999999999999999"),
        "rgb.tif",
        tmp_path / "rgb.tif",
        None,
        None,
        {},
    )


@pytest.mark.parametrize("from_file", [False, True])
def test_exact_roi_precision_and_identity(stack, from_file):
    pixels = np.array(
        [
            [[1, 0, 0], [65535, 1000, 0], [0, 1001, 0]],
            [[9, 0, 0], [2, 20, 0], [2, 30, 0]],
        ],
        dtype=np.uint16,
    )
    original = pixels.copy()
    if from_file:
        tifffile.imwrite(stack.path, pixels, photometric="rgb")
        pixels = decode_tiff(stack.path)
    regions = [
        Region("edge", RegionPurpose.DETAIL, 1, 0, 2, 1),
        Region("single", RegionPurpose.DETAIL, 2, 1, 1, 1),
        Region("noise", RegionPurpose.ON_OBJECT_NOISE, 0, 0, 2, 2),
    ]

    def alternate(pixels, region, params):
        assert region in regions
        return np.diff(pixels[:, :, params["channel"]].ravel()).sum()

    other = replace(DETAIL, implementation_id="test.alternate", function=alternate)
    square = replace(
        DETAIL,
        implementation_id="test.square",
        scientific_outcome="test squared change",
        unit="count²",
        function=lambda p, r, cfg: difference(p, r, cfg) ** 2,
    )
    overrides = {"channel": 1}
    plan = MetricCatalog([DETAIL, other, square]).resolve(
        {"test.delta": {}, "test.alternate": overrides, "test.square": {}}
    )
    overrides["channel"] = 2
    results = measure_stack(stack, pixels, regions, plan)
    assert [(m.metric_id, m.roi_id, m.outcome) for m in results] == [
        ("test.delta", "edge", -65535),
        ("test.delta", "single", 0),
        ("test.alternate", "edge", 1),
        ("test.alternate", "single", 0),
        ("test.square", "edge", 4294836225),
        ("test.square", "single", 0),
    ]
    assert all(
        m.available
        and m.stack == stack.id
        and m.retained_percent == stack.retained_percent
        for m in results
    )
    assert results[-1].unit == "count²"
    np.testing.assert_array_equal(pixels, original)


def test_local_failures_and_whole_stack(stack):
    pixels = np.zeros((2, 3, 3), dtype=np.uint16)
    reason = Reason("test_constant", "The test input is constant.")

    def conditional(p, r, cfg):
        return reason if r.region_id == "constant" else 0

    whole = replace(
        DETAIL,
        implementation_id="test.whole",
        purpose=None,
        function=lambda p, r, cfg: p.size if r is None else -1,
    )
    missing = replace(
        DETAIL,
        implementation_id="test.background",
        purpose=RegionPurpose.BACKGROUND_NOISE,
    )
    definitions = [replace(DETAIL, function=conditional), missing, whole]
    plan = MetricCatalog(definitions).resolve(
        {d.implementation_id: {} for d in definitions}
    )
    regions = [
        Region(name, RegionPurpose.DETAIL, x, 0, 1, 1)
        for name, x in [("outside", 3), ("constant", 1), ("usable", 2)]
    ]
    results = measure_stack(stack, pixels, regions, plan)
    assert [
        (m.roi_id, m.outcome.code if isinstance(m.outcome, Reason) else m.outcome)
        for m in results
    ] == [
        ("outside", "roi_out_of_bounds"),
        ("constant", "test_constant"),
        ("usable", 0),
        (None, "missing_roi"),
        (None, 18),
    ]


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_nonfinite_metric_outcome(stack, value):
    definition = replace(DETAIL, purpose=None, function=lambda p, r, cfg: value)
    plan = MetricCatalog([definition]).resolve({"test.delta": {}})
    (result,) = measure_stack(stack, np.zeros((1, 1, 3), dtype=np.uint16), [], plan)
    assert not result.available and result.outcome.code == "non_finite_result"


@pytest.mark.parametrize(
    "bad_selection",
    [
        {"unknown": {}},
        {"test.bad": {"unknown": 2}},
        {"test.bad": {"channel": True}},
        {"test.bad": {"channel": -1}},
        {"test.bad": {"channel": np.nan}},
    ],
)
def test_invalid_selection_prevents_all_measurement(stack, bad_selection):
    def never_run(*args):
        pytest.fail("metric executed before all selections were validated")

    catalog = MetricCatalog(
        [
            replace(DETAIL, function=never_run, purpose=None),
            replace(DETAIL, implementation_id="test.bad"),
        ]
    )
    with pytest.raises(ConfigurationError):
        plan = catalog.resolve({"test.delta": {}} | bad_selection)
        measure_stack(stack, np.zeros((1, 1, 3), dtype=np.uint16), [], plan)


def test_duplicate_implementation_id():
    with pytest.raises(ConfigurationError, match="duplicate"):
        MetricCatalog([DETAIL, DETAIL])


@pytest.mark.parametrize("invalid", ["invalid_parameter", "duplicate_id", "empty"])
def test_execution_rejects_unvalidated_selection_before_any_call(stack, invalid):
    calls = []

    def record_call(pixels, region, params):
        calls.append(params["channel"])
        return 0

    first = replace(DETAIL, purpose=None, function=record_call)
    second = replace(first, implementation_id="test.second")
    valid = MetricCatalog([first, second]).resolve(
        {"test.delta": {}, "test.second": {}}
    )
    a, b = valid
    entries = {
        "invalid_parameter": (a, replace(b, parameters={"channel": -1})),
        "duplicate_id": (a, a),
        "empty": (),
    }[invalid]
    with pytest.raises(ConfigurationError):
        measure_stack(stack, np.zeros((1, 1, 3), dtype=np.uint16), [], entries)
    assert calls == []


@pytest.mark.parametrize("from_file", [False, True])
def test_callback_receives_every_rgb_sample_of_multirow_roi(stack, from_file):
    pixels = np.arange(60, dtype=np.uint16).reshape(4, 5, 3) + 1000
    if from_file:
        tifffile.imwrite(stack.path, pixels, photometric="rgb")
        pixels = decode_tiff(stack.path)
    region = Region("interior", RegionPurpose.DETAIL, 1, 1, 3, 2)

    def inspect_roi(working, source_region, params):
        assert source_region == region
        assert working.shape == (2, 3, 3) and working.dtype == np.float64
        assert not working.flags.writeable
        np.testing.assert_array_equal(
            working,
            [
                [[1018, 1019, 1020], [1021, 1022, 1023], [1024, 1025, 1026]],
                [[1033, 1034, 1035], [1036, 1037, 1038], [1039, 1040, 1041]],
            ],
        )
        return 18

    plan = MetricCatalog([replace(DETAIL, function=inspect_roi)]).resolve(
        {"test.delta": {}}
    )
    (result,) = measure_stack(stack, pixels, [region], plan)
    assert (result.roi_id, result.outcome) == ("interior", 18)


def test_unexpected_error_propagates(stack):
    def broken(*args):
        raise ValueError("implementation error")

    plan = MetricCatalog([replace(DETAIL, purpose=None, function=broken)]).resolve(
        {"test.delta": {}}
    )
    with pytest.raises(ValueError, match="implementation error"):
        measure_stack(stack, np.zeros((1, 1, 3), dtype=np.uint16), [], plan)
