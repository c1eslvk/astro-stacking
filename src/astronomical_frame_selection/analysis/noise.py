"""Opt-in D57–D61 noise estimates on the approved RGB16 patches."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

import numpy as np

from ..domain import ImageSize, Reason, RecordingId, Region, RegionPurpose
from .metrics import MetricDefinition, Parameters
from .sharpness import Plane, intensity

PLANE = "pilot.plane_residual_std.v1"
HAAR = "pilot.haar_hh_mad.v1"
_DIVISOR = 0.6744897501960817
_PURPOSE = RegionPurpose.ON_OBJECT_NOISE
_REGIONS = {
    RecordingId("jupiter", "night-20261114", "DSCF5602"): Region(
        "noise", _PURPOSE, 210, 221, 8, 8
    ),
    RecordingId("saturn", "night-20261114", "DSCF5574"): Region(
        "noise", _PURPOSE, 221, 220, 8, 8
    ),
}


def check_support(recording: RecordingId, regions: Sequence[Region]) -> Reason | None:
    if not regions:
        return Reason("missing_roi", "No on-object noise region.")
    expected = _REGIONS.get(recording)
    if expected is None or tuple(regions) != (expected,):
        return Reason(
            "incomplete_support",
            f"{recording}: expected one approved noise ROI ({expected}), got {tuple(regions)}.",
        )
    return None


@dataclass
class Trace:
    """Production intermediates retained only during offline replay."""

    grids: dict[str, Plane] = field(default_factory=dict)
    scalars: dict[str, float] = field(default_factory=dict)

    def grid(
        self, name: str, values: Plane, region: Region, step: int = 1
    ) -> Reason | None:
        self.grids[name] = values
        shape = (8 // step, 8 // step)
        if values.shape != shape:
            return Reason(
                "incomplete_support",
                f"{name} at ({region.x}, {region.y}) stride {step}: expected {shape}, got {values.shape}.",
            )
        invalid = np.argwhere(~np.isfinite(values))
        if invalid.size:
            y, x = invalid[0]
            return Reason(
                "non_finite_intermediate",
                f"{name} at ({region.x + step * x}, {region.y + step * y}) is not finite.",
            )
        return None

    def scalar(self, name: str, value: float) -> Reason | None:
        self.scalars[name] = float(value)
        if not np.isfinite(value):
            return Reason("non_finite_intermediate", f"{name} is not finite.")
        return None


def _plane(values: Plane, region: Region, trace: Trace) -> float | Reason:
    axis = np.arange(8, dtype=np.float64) - 3.5
    u, v = axis[None, :], axis[:, None]
    a = values.sum() / 64
    b = (u * values).sum() / 336
    c = (v * values).sum() / 336
    for name, value in (("intercept", a), ("slope_x", b), ("slope_y", c)):
        if failure := trace.scalar(name, value):
            return failure
    residuals = values - (a + b * u + c * v)
    if failure := trace.grid("residual", residuals, region):
        return failure
    rss = (residuals**2).sum()
    if failure := trace.scalar("rss", rss):
        return failure
    return float(np.sqrt(rss / 61))


def _haar(values: Plane, region: Region, trace: Trace) -> float | Reason:
    hh = (
        values[::2, ::2] - values[::2, 1::2] - values[1::2, ::2] + values[1::2, 1::2]
    ) / 2
    if failure := trace.grid("hh", hh, region, 2):
        return failure
    center = np.median(hh)
    if failure := trace.scalar("hh_median", center):
        return failure
    deviations = np.abs(hh - center)
    if failure := trace.grid("deviation", deviations, region, 2):
        return failure
    mad = np.median(deviations)
    if failure := trace.scalar("mad", mad):
        return failure
    return float(mad / _DIVISOR)


def calculate(
    identifier: str, rgb: Plane, region: Region, trace: Trace
) -> float | Reason:
    if rgb.shape != (8, 8, 3) or (region.width, region.height) != (8, 8):
        return Reason(
            "incomplete_support", f"Expected 8x8 RGB at {region}, got {rgb.shape}."
        )
    values = intensity(rgb)
    if failure := trace.grid("intensity", values, region):
        return failure
    estimator = {PLANE: _plane, HAAR: _haar}[identifier]
    score = estimator(values, region, trace)
    if isinstance(score, Reason):
        return score
    if not np.isfinite(score):
        return Reason(
            "non_finite_result", f"{identifier} in {region.region_id} returned {score}."
        )
    if score < 0:
        return Reason(
            "negative_noise", f"{identifier} in {region.region_id} returned {score}."
        )
    return score


def _candidate(identifier: str, settings: Parameters) -> MetricDefinition:
    defaults = MappingProxyType(
        dict(red_weight=0.2126, green_weight=0.7152, blue_weight=0.0722, **settings)
    )

    def validate(parameters: Parameters) -> None:
        for name, value in defaults.items():
            if type(parameters[name]) is not type(value) or parameters[name] != value:
                raise ValueError(f"{name} is fixed at {value} for this pilot")

    def evaluate(
        rgb: Plane, region: Region | None, parameters: Parameters
    ) -> float | Reason:
        if region is None:
            return Reason("missing_roi", "No on-object noise region.")
        return calculate(identifier, rgb, region, Trace())

    return MetricDefinition(
        identifier,
        "on_object_noise",
        "code",
        _PURPOSE,
        evaluate,
        defaults,
        validate,
        check_support=check_support,
        required_size=ImageSize(448, 448),
    )


NOISE = (
    _candidate(PLANE, {"center_px": 3.5, "slope_divisor": 336, "residual_df": 61}),
    _candidate(HAAR, {"block_px": 2, "levels": 1, "gaussian_divisor": _DIVISOR}),
)
