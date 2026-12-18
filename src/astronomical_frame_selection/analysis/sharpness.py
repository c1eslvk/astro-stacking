"""Opt-in pilot detail sharpness on stored RGB16 codes (D40–D48, D52)."""

from collections.abc import Callable, Iterator, Sequence
from itertools import zip_longest
from types import MappingProxyType

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from ..domain import Reason, RecordingId, Region, RegionPurpose
from .metrics import MetricDefinition, Parameters

type Plane = NDArray[np.float64]

_RGB = (0.2126, 0.7152, 0.0722)
_SIGMA = 0.5
_MARGIN = 2

# D45 source coordinates, independently specified as half-open center ranges.
_CENTERS = {
    RecordingId("jupiter", "night-20261114", "DSCF5602"): (
        range(222, 232),
        range(218, 230),
    ),
    RecordingId("saturn", "night-20261114", "DSCF5574"): (
        range(231, 237),
        range(217, 225),
    ),
}


def response_centers(region: Region) -> Iterator[tuple[int, int]]:
    """Map the row-major response planes to source (x, y) positions."""
    for y in range(region.y + _MARGIN, region.y + region.height - _MARGIN):
        for x in range(region.x + _MARGIN, region.x + region.width - _MARGIN):
            yield x, y


def check_support(recording: RecordingId, detail: Sequence[Region]) -> Reason | None:
    """Require the single approved detail ROI and every D45 center before arithmetic."""
    if not detail:
        return Reason("missing_roi", "No detail region.")
    if recording not in _CENTERS:
        return Reason("incomplete_support", f"No D45 support defined for {recording}.")
    if (
        len(detail) != 1
        or detail[0].region_id != "detail"
        or detail[0].purpose != RegionPurpose.DETAIL
    ):
        return Reason(
            "incomplete_support",
            f"Expected one detail ROI named 'detail', got {tuple(detail)}.",
        )
    region = detail[0]
    xs, ys = _CENTERS[recording]
    expected = ((x, y) for y in ys for x in xs)
    for wanted, actual in zip_longest(expected, response_centers(region)):
        if wanted != actual:
            count = max(0, region.width - 2 * _MARGIN) * max(
                0, region.height - 2 * _MARGIN
            )
            return Reason(
                "incomplete_support",
                f"{recording.recording_id}: expected {len(xs) * len(ys)} centers, got {count}. First difference: expected {wanted}, got {actual}.",
            )
    return None


def intensity(rgb: Plane) -> Plane:
    """D41 weighted codes in RGB order, with no transfer or range conversion."""
    r, g, b = _RGB
    return r * rgb[..., 0] + g * rgb[..., 1] + b * rgb[..., 2]


def laplacian(values: Plane) -> Plane:
    """D42 signed axial differences on D45 centers, without smoothing."""
    center = values[2:-2, 2:-2]
    return (
        (values[2:-2, 1:-3] - center)
        + (values[2:-2, 3:-1] - center)
        + (values[1:-3, 2:-2] - center)
        + (values[3:-1, 2:-2] - center)
    )


def gaussian_weights() -> Plane:
    """D44 sampled 3 by 3 Gaussian with unit sum."""
    y, x = np.mgrid[-1:2, -1:2]
    weights = np.exp(-(x * x + y * y) / (2 * _SIGMA**2))
    return weights / weights.sum()


def smooth(values: Plane, weights: Plane) -> Plane:
    """Valid correlation on the full ROI, preserving a one-pixel Sobel halo."""
    windows = sliding_window_view(values, (3, 3))
    return (windows * weights).sum(axis=(-2, -1))


def sobel(smoothed: Plane) -> tuple[Plane, Plane]:
    """D43 signed derivatives per pixel, positive right and down."""
    dx = smoothed[:, 2:] - smoothed[:, :-2]
    dy = smoothed[2:, :] - smoothed[:-2, :]
    gx = (dx[:-2] + 2 * dx[1:-1] + dx[2:]) / 8
    gy = (dy[:, :-2] + 2 * dy[:, 1:-1] + dy[:, 2:]) / 8
    return gx, gy


def _check(stage: str, values: Plane, region: Region, margin: int) -> Reason | None:
    expected = (region.height - 2 * margin, region.width - 2 * margin)
    if values.shape != expected:
        return Reason(
            "incomplete_support",
            f"{stage}: expected {expected}, got {values.shape} at inset {margin}.",
        )
    invalid = ~np.isfinite(values)
    if invalid.any():
        row, col = np.argwhere(invalid)[0]
        return Reason(
            "non_finite_intermediate",
            f"{stage} at ({region.x + margin + col}, {region.y + margin + row}) is not finite.",
        )
    return None


def _variance(values: Plane, region: Region) -> float | Reason:
    response = laplacian(values)
    if failure := _check("Laplacian", response, region, _MARGIN):
        return failure
    mean = response.mean()
    if not np.isfinite(mean):
        return Reason("non_finite_intermediate", "Mean Laplacian is not finite.")
    deviations_squared = (response - mean) ** 2
    if failure := _check("Squared deviation", deviations_squared, region, _MARGIN):
        return failure
    return float(deviations_squared.mean())


def _gradient(values: Plane, region: Region) -> float | Reason:
    weights = gaussian_weights()
    if weights.shape != (3, 3):
        return Reason(
            "incomplete_support",
            f"Gaussian weights: expected (3, 3), got {weights.shape}.",
        )
    invalid = ~np.isfinite(weights)
    if invalid.any():
        row, col = np.argwhere(invalid)[0]
        return Reason(
            "non_finite_intermediate",
            f"Gaussian weights at offset ({col - 1}, {row - 1}) are not finite.",
        )
    blurred = smooth(values, weights)
    if failure := _check("Gaussian smoothing", blurred, region, 1):
        return failure
    gx, gy = sobel(blurred)
    for name, response in (("Gx", gx), ("Gy", gy)):
        if failure := _check(name, response, region, _MARGIN):
            return failure
    energy = gx**2 + gy**2
    if failure := _check("Gradient energy", energy, region, _MARGIN):
        return failure
    return float(energy.mean())


def _candidate(
    identifier: str,
    unit: str,
    settings: Parameters,
    calculate: Callable[[Plane, Region], float | Reason],
) -> MetricDefinition:
    defaults = MappingProxyType(
        dict(
            red_weight=_RGB[0],
            green_weight=_RGB[1],
            blue_weight=_RGB[2],
            margin_px=_MARGIN,
            **settings,
        )
    )

    def validate(parameters: Parameters) -> None:
        for name, value in defaults.items():
            if type(parameters[name]) is not type(value) or parameters[name] != value:
                raise ValueError(f"{name} is fixed at {value} for this pilot")

    def evaluate(
        rgb: Plane, region: Region | None, parameters: Parameters
    ) -> float | Reason:
        if region is None:
            return Reason("missing_roi", "No detail region.")
        if min(region.width, region.height) < 2 * _MARGIN + 1:
            return Reason(
                "incomplete_support",
                f"Expected at least 5x5, got {region.width}x{region.height}.",
            )
        values = intensity(rgb)
        if failure := _check("Intensity", values, region, 0):
            return failure
        score = calculate(values, region)
        if isinstance(score, Reason):
            return score
        # Measurement classifies non-finite final results separately.
        if np.isfinite(score) and score < 0:
            return Reason(
                "negative_sharpness",
                f"{identifier} in {region.region_id} returned {score}.",
            )
        return score

    return MetricDefinition(
        identifier,
        "detail_sharpness",
        unit,
        RegionPurpose.DETAIL,
        evaluate,
        defaults,
        validate,
        check_support=check_support,
    )


SHARPNESS = (
    _candidate(
        "pilot.laplacian_variance.v1",
        "code^2/px^4",
        {"neighbors": 4, "ddof": 0},
        _variance,
    ),
    _candidate(
        "pilot.mean_squared_gradient.v1",
        "code^2/px^2",
        {"sigma_px": _SIGMA, "gaussian_size": 3, "sobel_divisor": 8},
        _gradient,
    ),
)
