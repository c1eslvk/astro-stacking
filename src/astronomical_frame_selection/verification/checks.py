"""D51 and D63 comparisons and NumPy replay, separate from scalar arithmetic."""

from dataclasses import dataclass, field
from fractions import Fraction
from math import isfinite

import numpy as np
from numpy.typing import NDArray

from ..analysis import noise, sharpness
from ..domain import ImageSize, Reason, Region
from .scalar import Calculation, Grid, Point

LIMITS = {
    "gaussian": (1e-15, 1e-12),
    "intensity": (1e-10, 1e-12),
    "smoothed": (1e-10, 1e-12),
    "laplacian": (1e-9, 1e-10),
    "gx": (1e-9, 1e-10),
    "gy": (1e-9, 1e-10),
    "score": (1e-8, 1e-10),
}
UNITS = {
    "gaussian": "1",
    "intensity": "code",
    "smoothed": "code",
    "laplacian": "code/px^2",
    "gx": "code/px",
    "gy": "code/px",
}


NOISE_LIMITS = {
    "intensity": (1e-10, 1e-12),
    "intercept": (1e-10, 1e-12),
    "slope_x": (1e-9, 1e-10),
    "slope_y": (1e-9, 1e-10),
    "residual": (1e-9, 1e-10),
    "rss": (1e-8, 1e-10),
    "hh": (1e-9, 1e-10),
    "hh_median": (1e-9, 1e-10),
    "deviation": (1e-9, 1e-10),
    "mad": (1e-9, 1e-10),
    "score": (1e-9, 1e-10),
}
NOISE_UNITS = {"slope_x": "code/px", "slope_y": "code/px", "rss": "code^2"}
type Limits = dict[str, tuple[float, float]]


def allowance(stage: str, a: float, b: float, limits: Limits = LIMITS) -> float:
    absolute, relative = limits[stage]
    return max(absolute, relative * max(abs(a), abs(b)))


def change_limit(
    a: float, ref_a: float, b: float, ref_b: float, limits: Limits = LIMITS
) -> Fraction:
    """D51 exact subtraction gaps for the represented operands, including cancellation."""

    def gap(x: float, y: float) -> Fraction:
        return abs(Fraction(x - y) - Fraction(x) + Fraction(y))

    return (
        Fraction(allowance("score", a, b, limits))
        + Fraction(allowance("score", ref_a, ref_b, limits))
        + gap(a, ref_a)
        + gap(b, ref_b)
    )


def replay(rgb: NDArray[np.uint16], region: Region) -> Calculation:
    """Replay production helpers from original samples. Never pass this trace to scalar."""
    x, y = region.x, region.y
    values = rgb[y : y + region.height, x : x + region.width].astype(np.float64)
    intensity = sharpness.intensity(values)
    weights = sharpness.gaussian_weights()
    blurred = sharpness.smooth(intensity, weights)
    gx, gy = sharpness.sobel(blurred)

    def grid(plane: sharpness.Plane, left: int, top: int) -> Grid:
        return {(left + c, top + r): float(v) for (r, c), v in np.ndenumerate(plane)}

    def responses(plane: sharpness.Plane) -> Grid:
        if plane.shape != (region.height - 4, region.width - 4):
            return grid(plane, x + 2, y + 2)
        return dict(
            zip(sharpness.response_centers(region), map(float, plane.flat), strict=True)
        )

    stages = dict(
        intensity=grid(intensity, x, y),
        gaussian=grid(weights, -1, -1),
        smoothed=grid(blurred, x + 1, y + 1),
        laplacian=responses(sharpness.laplacian(intensity)),
        gx=responses(gx),
        gy=responses(gy),
    )
    scores = {}
    for metric in sharpness.SHARPNESS:
        value = metric.function(values, region, metric.defaults)
        scores[metric.implementation_id] = (
            value.code
            if isinstance(value, Reason)
            else float(value)
            if isfinite(value)
            else "non_finite_result"
        )
    return Calculation(stages, scores)


def replay_noise(rgb: NDArray[np.uint16], region: Region, metric: str) -> Calculation:
    """Replay one candidate, retaining its actual input and intermediate values."""
    patch = rgb[region.slices(ImageSize(rgb.shape[1], rgb.shape[0]))]
    trace = noise.Trace()
    result = noise.calculate(metric, patch.astype(np.float64), region, trace)
    samples = {
        (region.x + x, region.y + y): tuple(map(int, sample))
        for y, row in enumerate(patch)
        for x, sample in enumerate(row)
    }
    stages = {}
    for name, grid in trace.grids.items():
        stride = 2 if name in ("hh", "deviation") else 1
        stages[name] = {
            (region.x + stride * x, region.y + stride * y): float(value)
            for (y, x), value in np.ndenumerate(grid)
        }
    score = result.code if isinstance(result, Reason) else result
    return Calculation(stages, {metric: score}, trace.scalars, samples)


def _exact(a: object, b: object) -> bool:
    """Compare nested evidence without equating booleans and numeric values."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_exact(v, b[k]) for k, v in a.items())
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_exact(x, y) for x, y in zip(a, b))
    return a == b


def _positions(name: str, rectangle: tuple[int, int, int, int]) -> list[Point]:
    """D44 offsets or D45 source coordinates, independent of both traces."""
    x, y, width, height = rectangle
    if name in ("hh", "deviation"):
        return [(x + 2 * i, y + 2 * j) for j in range(4) for i in range(4)]
    if name in ("samples", "residual"):
        return [(x + i, y + j) for j in range(8) for i in range(8)]
    if name == "gaussian":
        return [(u, v) for v in range(-1, 2) for u in range(-1, 2)]
    inset = {"intensity": 0, "smoothed": 1, "laplacian": 2, "gx": 2, "gy": 2}[name]
    return [
        (u, v)
        for v in range(y + inset, y + height - inset)
        for u in range(x + inset, x + width - inset)
    ]


@dataclass
class Checks:
    """Keep passing values as well as discrepancies. No automatic acceptance."""

    rows: list[dict] = field(default_factory=list)
    noise: bool = False

    @property
    def limits(self) -> Limits:
        return NOISE_LIMITS if self.noise else LIMITS

    def compare(
        self,
        key: dict,
        stage: str,
        a: object,
        b: object,
        *,
        point: Point | None = None,
        limit: float | Fraction | None = None,
        unit: str = "1",
    ) -> None:
        error = None
        if limit is None:
            ok = _exact(a, b)
        else:
            error = abs(Fraction(a) - Fraction(b))
            ok = error <= limit
        self.rows.append(
            dict(
                **key,
                stage=stage,
                coordinate=point,
                unit=unit,
                production=a,
                independent=b,
                rule="exact" if limit is None else ("D63" if self.noise else "D51"),
                limit=limit,
                discrepancy=error,
                finding=None if ok else "verification_mismatch",
                investigation=None if ok else "pending",
            )
        )

    def planes(
        self,
        key: dict,
        production: Calculation,
        independent: Calculation,
        stages: tuple[str, ...],
        rectangle: tuple[int, int, int, int],
    ) -> None:
        if self.noise:
            required = _positions("samples", rectangle)
            for side, trace in (("production", production), ("scalar", independent)):
                self.compare(
                    key, "samples_" + side + "_support", list(trace.samples), required
                )
            for point in required:
                self.compare(
                    key,
                    "samples",
                    production.samples.get(point),
                    independent.samples.get(point),
                    point=point,
                    unit="RGB16",
                )
        for name in stages:
            if self.noise and name not in ("intensity", "residual", "hh", "deviation"):
                self._number(
                    key,
                    name,
                    production.scalars.get(name),
                    independent.scalars.get(name),
                    None,
                )
                continue
            left = production.stages.get(name, {})
            right = independent.stages.get(name, {})
            required = _positions(name, rectangle)
            for side, grid in (("production", left), ("scalar", right)):
                self.compare(key, f"{name}_{side}_support", list(grid), required)
            self.compare(key, name + "_count", len(left), len(right))
            for p in dict.fromkeys((*left, *right)):
                a, b = left.get(p), right.get(p)
                self._number(key, name, a, b, p)

    def _number(
        self,
        key: dict,
        name: str,
        a: float | None,
        b: float | None,
        point: Point | None,
    ) -> None:
        unit = NOISE_UNITS.get(name, "code") if self.noise else UNITS[name]
        if a is not None and b is not None and isfinite(a) and isfinite(b):
            self.compare(
                key,
                name,
                a,
                b,
                point=point,
                limit=allowance(name, a, b, self.limits),
                unit=unit,
            )
        else:
            self.compare(key, name, str(a), str(b), point=point, unit=unit)
            if (a is None) == (b is None):
                self.compare(key, name + "_finite", False, True, point=point)
