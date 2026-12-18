"""Independent scalar D62 arithmetic from original samples and absolute coordinates."""

from math import fsum, isfinite, sqrt
from sys import float_info

from .scalar import Calculation, Grid, Outcome, Raster

PLANE = "pilot.plane_residual_std.v1"
HAAR = "pilot.haar_hh_mad.v1"


def _score(value: float) -> Outcome:
    if not isfinite(value):
        return "non_finite_result"
    return "negative_noise" if value < 0 else value


def _plane(trace: Calculation, xs: range, ys: range) -> Outcome:
    values = trace.stages["intensity"]
    a = fsum(values.values()) / 64
    columns = [fsum(values[x, y] for y in ys) / 8 for x in xs]
    rows = [fsum(values[x, y] for x in xs) / 8 for y in ys]

    def slope(means: list[float]) -> float:
        return fsum((i - 3.5) * mean for i, mean in enumerate(means)) / 42

    b, c = slope(columns), slope(rows)
    trace.scalars.update(intercept=a, slope_x=b, slope_y=c)
    if not all(map(isfinite, (a, b, c))):
        return "non_finite_intermediate"
    residuals: Grid = {}
    trace.stages["residual"] = residuals
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            residuals[x, y] = values[x, y] - fsum((a, b * (i - 3.5), c * (j - 3.5)))
    if residuals.keys() != values.keys():
        return "incomplete_support"
    if not all(map(isfinite, residuals.values())):
        return "non_finite_intermediate"
    rss = fsum(r * r for r in residuals.values())
    trace.scalars["rss"] = rss
    if not isfinite(rss):
        return "non_finite_intermediate"
    return _score(sqrt(rss / 61))


def _median(grid: Grid) -> float:
    ordered = sorted(grid.values())
    return (ordered[7] + ordered[8]) / 2


def _haar(trace: Calculation, xs: range, ys: range) -> Outcome:
    values = trace.stages["intensity"]
    hh: Grid = {}
    trace.stages["hh"] = hh
    for y in ys[::2]:
        for x in xs[::2]:
            upper = values[x, y] - values[x + 1, y]
            lower = values[x, y + 1] - values[x + 1, y + 1]
            hh[x, y] = (upper - lower) / 2
    if set(hh) != {
        (xs.start + 2 * i, ys.start + 2 * j) for i in range(4) for j in range(4)
    }:
        return "incomplete_support"
    if not all(map(isfinite, hh.values())):
        return "non_finite_intermediate"
    center = _median(hh)
    trace.scalars["hh_median"] = center
    if not isfinite(center):
        return "non_finite_intermediate"
    deviations = {p: abs(value - center) for p, value in hh.items()}
    trace.stages["deviation"] = deviations
    if not all(map(isfinite, deviations.values())):
        return "non_finite_intermediate"
    mad = _median(deviations)
    trace.scalars["mad"] = mad
    if not isfinite(mad):
        return "non_finite_intermediate"
    return _score(mad / 0.6744897501960817)


def calculate(rgb: Raster, rectangle: tuple[int, int, int, int]) -> Calculation:
    if (float_info.radix, float_info.mant_dig, float_info.max_exp) != (2, 53, 1024):
        raise RuntimeError("D62 requires binary64")
    left, top, width, height = rectangle
    trace = Calculation({"intensity": {}}, {})

    def failed(code: str) -> Calculation:
        trace.scores = {PLANE: code, HAAR: code}
        return trace

    if (width, height) != (8, 8):
        return failed("incomplete_support")
    xs, ys = range(left, left + 8), range(top, top + 8)
    if (
        min(left, top) < 0
        or ys.stop > len(rgb)
        or any(len(rgb[y]) < xs.stop for y in ys)
    ):
        return failed("roi_out_of_bounds")
    values = trace.stages["intensity"]
    for y in ys:
        for x in xs:
            sample = rgb[y][x]
            if len(sample) != 3:
                return failed("incomplete_support")
            r, g, b = map(float, sample)
            if not all(map(isfinite, (r, g, b))):
                return failed("non_finite_intermediate")
            trace.samples[x, y] = tuple(map(int, sample))
            values[x, y] = fsum((0.2126 * r, 0.7152 * g, 0.0722 * b))
            if not isfinite(values[x, y]):
                return failed("non_finite_intermediate")
    if len(values) != 64:
        return failed("incomplete_support")
    trace.scores[PLANE] = _plane(trace, xs, ys)
    trace.scores[HAAR] = _haar(trace, xs, ys)
    return trace
