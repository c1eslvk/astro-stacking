"""D74 disk measurements on stored RGB16 codes. No display transforms."""

from collections.abc import Callable, Sequence

import numpy as np

from ..domain import Reason, RecordingId, Region, RegionPurpose
from .comparisons import ParetoInputs
from .metrics import MetricDefinition, MetricTrace, Parameters
from .sharpness import Plane, gaussian_weights, intensity, smooth, sobel

SHARPNESS_ID = "planet.gradient.v1"
NOISE_ID = "planet.residual.v1"
PARETO = ParetoInputs(SHARPNESS_ID, NOISE_ID)
DETAIL_SIZE = {"jupiter": (14, 16), "saturn": (10, 12)}
OFFSETS = ((1, 0), (0, 1), (1, 1), (1, -1), (2, 0), (0, 2))
PAIR_COUNTS = (56, 56, 49, 49, 48, 48)
RGB = dict(red_weight=0.2126, green_weight=0.7152, blue_weight=0.0722)


def _support(recording: RecordingId, regions: Sequence[Region]) -> Reason | None:
    size = DETAIL_SIZE.get(recording.object_id.casefold())
    if size is None:
        return Reason(
            "unsupported_target",
            "Planetary measurements support Jupiter and Saturn only.",
        )
    if len(regions) != 1:
        return Reason(
            "incomplete_support", "Select one reviewed rectangle per measurement."
        )
    region = regions[0]
    if region.purpose == RegionPurpose.ON_OBJECT_NOISE:
        size = (8, 8)
    if (region.width, region.height) != size:
        return Reason(
            "incomplete_support",
            f"{region.region_id}: expected {size[0]} x {size[1]} pixels (width x height).",
        )
    return None


def sharpness(
    rgb: Plane, region: Region | None, parameters: Parameters
) -> MetricTrace | Reason:
    """Mean squared Sobel response on the valid 5 x 5 support, in code²/px²."""
    values = intensity(rgb)
    blurred = smooth(values, gaussian_weights())
    gx, gy = sobel(blurred)
    score = float(np.mean(gx * gx + gy * gy))
    return MetricTrace(score, dict(detail=values, smooth=blurred, gx=gx, gy=gy))


def noise(
    rgb: Plane, region: Region | None, parameters: Parameters
) -> MetricTrace | Reason:
    """RMS of short-lag residual differences scaled by 1/sqrt(2), in code units."""
    return residual_noise(rgb, 8, PAIR_COUNTS)


def residual_noise(
    rgb: Plane, side: int, counts: tuple[int, ...]
) -> MetricTrace | Reason:
    """Fit the full quadratic on a fixed square, weighting each offset equally."""
    values = intensity(rgb)
    y, x = (np.indices((side, side), dtype=np.float64) - (side - 1) / 2).reshape(
        2, side**2
    )
    design = np.column_stack((np.ones(side**2), x, y, x * x, x * y, y * y))
    try:
        coefficients, _, rank, _ = np.linalg.lstsq(design, values.ravel(), rcond=None)
    except np.linalg.LinAlgError:
        return Reason("fit_failed", "Quadratic least-squares fit did not converge.")
    if rank != 6:
        return Reason("fit_failed", "Rank-deficient quadratic fit.")
    residual = values - (design @ coefficients).reshape(side, side)
    components = []
    for (dx, dy), count in zip(OFFSETS, counts, strict=True):
        top, end = max(0, -dy), min(side, side - dy)
        dif = residual[top + dy : end + dy, dx:] - residual[top:end, : side - dx]
        if dif.size != count:
            return Reason(
                "incomplete_support", f"Expected {count} pairs at ({dx}, {dy})."
            )
        components.append(float(np.mean(dif * dif) / 2))
    score = float(np.sqrt(np.mean(components)))
    return MetricTrace(
        score, dict(patch=values, residual=residual, components=np.array(components))
    )


def _fixed(defaults: Parameters) -> Callable[[Parameters], None]:
    def validate(parameters: Parameters) -> None:
        for name, value in defaults.items():
            if type(parameters[name]) is not type(value) or parameters[name] != value:
                raise ValueError(f"{name} is fixed at {value} for D74")

    return validate


_DETAIL = dict(
    **RGB,
    gaussian_size=3,
    sigma_px=0.5,
    sobel_divisor=8,
    margin_px=2,
    jupiter_size="14x16",
    saturn_size="10x12",
)
_NOISE = dict(
    **RGB,
    size_px=8,
    center_px=3.5,
    polynomial_degree=2,
    offsets_px=str(OFFSETS),
    pair_counts=str(PAIR_COUNTS),
    weight_per_offset=1 / 6,
)

PLANETARY = (
    MetricDefinition(
        SHARPNESS_ID,
        "detail_sharpness",
        "code^2/px^2",
        RegionPurpose.DETAIL,
        sharpness,
        _DETAIL,
        _fixed(_DETAIL),
        _support,
    ),
    MetricDefinition(
        NOISE_ID,
        "on_object_noise",
        "code",
        RegionPurpose.ON_OBJECT_NOISE,
        noise,
        _NOISE,
        _fixed(_NOISE),
        _support,
    ),
)
