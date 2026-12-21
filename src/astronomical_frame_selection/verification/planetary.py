"""Check verified image metrics before they can enter comparisons or Pareto summaries."""

from dataclasses import dataclass, field, replace
from math import isfinite, ulp

import numpy as np
from numpy.typing import NDArray

from ..analysis import lunar
from ..analysis.comparisons import Comparison
from ..analysis.contrast import WINDOWS
from ..analysis.metrics import MetricTrace
from ..analysis.planetary import NOISE_ID, SHARPNESS_ID
from ..domain import Reason, Region, StackId
from . import contrast_scalar, lunar_scalar, planetary_scalar

CONTRAST_LIMITS = {
    "window_means": (1e-10, 1e-12),
    "window_ratios": (1e-14, 1e-12),
    **{key: (1e-14, 1e-12) for key in WINDOWS},
}

# Absolute and relative tolerances. The absolute term has the units of the stage.
LIMITS = {
    "detail": (1e-10, 1e-12),
    "patch": (1e-10, 1e-12),
    "smooth": (1e-10, 1e-12),
    "gx": (1e-9, 1e-10),
    "gy": (1e-9, 1e-10),
    "residual": (1e-9, 1e-10),
    "components": (1e-8, 1e-10),
    SHARPNESS_ID: (1e-8, 1e-10),
    NOISE_ID: (1e-9, 1e-10),
}


LUNAR_LIMITS = {k: v for k, v in LIMITS.items() if k not in (SHARPNESS_ID, NOISE_ID)}
LUNAR_LIMITS.update(
    {
        lunar.SHARP: LIMITS[SHARPNESS_ID],
        lunar.NOISE: LIMITS[NOISE_ID],
        **CONTRAST_LIMITS,
    }
)


@dataclass(frozen=True)
class StageCheck:
    count: int
    max_gap: float
    max_fraction_of_limit: float


@dataclass
class Verification:
    stack: StackId
    metric_id: str
    roi_id: str
    stages: dict[str, StageCheck] = field(default_factory=dict)
    primary: float | None = None
    independent: float | None = None
    components_code_squared: tuple[float, ...] = ()
    primary_delta: float | None = None
    independent_delta: float | None = None
    delta_limit: float | None = None
    failure: Reason | None = None

    @property
    def limits(self) -> dict[str, tuple[float, float]]:
        if self.metric_id in (lunar.SHARP, lunar.NOISE):
            return LUNAR_LIMITS
        return CONTRAST_LIMITS if self.metric_id in WINDOWS else LIMITS

    def fail(self, stage: str) -> Reason:
        self.failure = Reason(
            "verification_failed", f"{self.metric_id} on {self.stack.stack_id}: {stage}"
        )
        return self.failure

    def compare(self, name: str, a: object, b: object) -> Reason | None:
        left, right = np.asarray(a), np.asarray(b)
        if left.shape != right.shape or left.size == 0:
            return self.fail(f"{name} support mismatch")
        if not (np.isfinite(left).all() and np.isfinite(right).all()):
            return self.fail(f"{name} non-finite value")
        absolute, relative = self.limits[name]
        limits = np.maximum(
            absolute, relative * np.maximum(np.abs(left), np.abs(right))
        )
        gap = np.abs(left - right)
        self.stages[name] = StageCheck(
            left.size, float(gap.max()), float((gap / limits).max())
        )
        if (gap > limits).any():
            index = np.unravel_index(np.argmax(gap / limits), gap.shape)
            return self.fail(
                f"{name} outside tolerance at {tuple(map(int, index))}: "
                f"{left[index]} vs {right[index]}, limit {limits[index]}"
            )
        return None

    def check(
        self,
        pixels: NDArray[np.uint16],
        region: Region,
        working: NDArray[np.float64],
        trace: MetricTrace,
    ) -> Reason | None:
        """Index original RGB triplets independently of production slicing."""
        patch = [
            [pixels[y, x].tolist() for x in range(region.x, region.x + region.width)]
            for y in range(region.y, region.y + region.height)
        ]
        if not np.array_equal(patch, working):
            return self.fail("source sample mismatch")
        self.stages["rgb"] = StageCheck(working.size, 0.0, 0.0)
        if self.metric_id in WINDOWS:
            reference = contrast_scalar.reference(patch, WINDOWS[self.metric_id])
        elif self.metric_id in (lunar.SHARP, lunar.NOISE):
            reference = lunar_scalar.reference(
                patch, detail=self.metric_id == lunar.SHARP
            )
        elif self.metric_id == SHARPNESS_ID:
            reference = planetary_scalar.sharpness(patch)
        elif self.metric_id == NOISE_ID:
            reference = planetary_scalar.noise(patch)
        else:
            return self.fail("unknown verification method")
        independent = reference.pop("score")
        if (
            not isfinite(trace.score)
            or not isfinite(independent)
            or min(trace.score, independent) < 0
        ):
            return self.fail("invalid score")
        self.primary, self.independent = trace.score, independent
        if reference.keys() != trace.stages.keys():
            return self.fail("missing or unexpected stages")
        for stage, expected in reference.items():
            value = trace.stages[stage]
            if failure := self.compare(stage, value, expected):
                return failure
            if stage == "components":
                self.components_code_squared = tuple(map(float, value))
        return self.compare(self.metric_id, trace.score, independent)

    def allowance(self) -> float:
        absolute, relative = self.limits[self.metric_id]
        if self.primary is None or self.independent is None:
            raise ValueError("Missing verified operands")
        return max(absolute, relative * max(abs(self.primary), abs(self.independent)))


@dataclass
class ContrastVerification(Verification):
    minimum_mean: float | None = None
    zero_rgb: tuple[int, ...] = ()
    maximum_rgb: tuple[int, ...] = ()

    def check(
        self,
        pixels: NDArray[np.uint16],
        region: Region,
        working: NDArray[np.float64],
        trace: MetricTrace,
    ) -> Reason | None:
        self.zero_rgb = tuple(map(int, np.sum(working == 0, axis=(0, 1))))
        self.maximum_rgb = tuple(map(int, np.sum(working == 65535, axis=(0, 1))))
        if "window_means" in trace.stages:
            self.minimum_mean = float(trace.stages["window_means"].min())
        return super().check(pixels, region, working, trace)


def verify_changes(
    comparisons: tuple[Comparison, ...], checks: list[Verification]
) -> tuple[Comparison, ...]:
    """Independently locate 100% and compare signed changes before aggregation."""
    by_key = {(c.stack, c.metric_id): c for c in checks}
    references = {
        c.tested.metric_id: by_key[c.tested.stack, c.tested.metric_id]
        for c in comparisons
        if c.tested.retained_percent == 100
        and c.tested.available
        and (c.tested.stack, c.tested.metric_id) in by_key
    }
    result = []
    for row in comparisons:
        m = row.tested
        if isinstance(row.difference, Reason) or m.metric_id not in (
            *WINDOWS,
            lunar.SHARP,
            lunar.NOISE,
            SHARPNESS_ID,
            NOISE_ID,
        ):
            result.append(row)
            continue
        check = by_key[m.stack, m.metric_id]
        ref = references.get(m.metric_id)
        if (
            ref is None
            or ref.stack != row.reference
            or ref.roi_id != check.roi_id
            or check.independent is None
            or ref.independent is None
        ):
            result.append(replace(row, difference=check.fail("invalid reference")))
            continue
        other = check.independent - ref.independent
        limit = check.allowance() + ref.allowance() + ulp(row.difference) + ulp(other)
        gap = abs(row.difference - other)
        check.independent_delta = other
        check.delta_limit = limit
        if not isfinite(gap):
            row = replace(row, difference=check.fail("non-finite change"))
        else:
            check.primary_delta = row.difference
            check.stages["change"] = StageCheck(1, gap, gap / limit)
            if gap > limit:
                row = replace(row, difference=check.fail("change outside tolerance"))
        result.append(row)
    return tuple(result)
