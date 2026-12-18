"""Independent D41–D48 calculation. Inputs are original RGB samples and geometry only."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from math import exp, fsum, isfinite
from sys import float_info

type Point = tuple[int, int]
type Grid = dict[Point, float]
type Raster = Sequence[Sequence[Sequence[int]]]
type Outcome = float | str

LAPLACIAN = "pilot.laplacian_variance.v1"
GRADIENT = "pilot.mean_squared_gradient.v1"


@dataclass
class Calculation:
    stages: dict[str, Grid]
    scores: dict[str, Outcome]
    scalars: dict[str, float] = field(default_factory=dict)
    samples: dict[Point, tuple[int, ...]] = field(default_factory=dict)


def _score(terms: list[float], count: int) -> Outcome:
    if len(terms) != count:
        return "incomplete_support"
    if not all(map(isfinite, terms)):
        return "non_finite_intermediate"
    value = fsum(terms) / count
    if not isfinite(value):
        return "non_finite_result"
    return "negative_sharpness" if value < 0 else value


def calculate(rgb: Raster, rectangle: tuple[int, int, int, int]) -> Calculation:
    """Use absolute source coordinates, direct 2-D sums and binary64 arithmetic."""
    if (float_info.radix, float_info.mant_dig, float_info.max_exp) != (2, 53, 1024):
        raise RuntimeError("D50 requires binary64")
    left, top, width, height = rectangle
    right, bottom = left + width, top + height
    stages: dict[str, Grid] = {}

    def failed(code: str) -> Calculation:
        return Calculation(stages, {LAPLACIAN: code, GRADIENT: code})

    if (
        min(left, top) < 0
        or bottom > len(rgb)
        or any(len(rgb[y]) < right for y in range(top, bottom))
    ):
        return failed("roi_out_of_bounds")
    if min(width, height) < 5:
        return failed("incomplete_support")
    intensity: Grid = {}
    stages["intensity"] = intensity
    for y in range(top, bottom):
        for x in range(left, right):
            red, green, blue = map(float, rgb[y][x])
            if not all(map(isfinite, (red, green, blue))):
                return failed("non_finite_intermediate")
            intensity[x, y] = fsum((0.2126 * red, 0.7152 * green, 0.0722 * blue))
    centers = [
        (x, y) for y in range(top + 2, bottom - 2) for x in range(left + 2, right - 2)
    ]
    count = (width - 4) * (height - 4)
    lap = {
        (x, y): fsum(
            (
                intensity[x - 1, y],
                intensity[x + 1, y],
                intensity[x, y - 1],
                intensity[x, y + 1],
                -4 * intensity[x, y],
            )
        )
        for x, y in centers
    }
    stages["laplacian"] = lap
    mean = fsum(lap.values()) / count
    variance = _score([(v - mean) ** 2 for v in lap.values()], count)
    raw = {(u, v): exp(-2.0 * (u * u + v * v)) for v in (-1, 0, 1) for u in (-1, 0, 1)}
    total = fsum(raw.values())
    weights = {p: w / total for p, w in raw.items()}
    stages["gaussian"] = weights
    blurred = {
        (x, y): fsum(w * intensity[x + u, y + v] for (u, v), w in weights.items())
        for y in range(top + 1, bottom - 1)
        for x in range(left + 1, right - 1)
    }
    stages["smoothed"] = blurred
    kernel = ((-1, 0, 1), (-2, 0, 2), (-1, 0, 1))
    gx: Grid = {}
    gy: Grid = {}
    for x, y in centers:
        gx[x, y] = (
            fsum(kernel[v + 1][u + 1] * blurred[x + u, y + v] for u, v in weights) / 8
        )
        gy[x, y] = (
            fsum(kernel[u + 1][v + 1] * blurred[x + u, y + v] for u, v in weights) / 8
        )
    stages.update(gx=gx, gy=gy)
    energy = _score([gx[p] ** 2 + gy[p] ** 2 for p in centers], count)
    return Calculation(stages, {LAPLACIAN: variance, GRADIENT: energy})
