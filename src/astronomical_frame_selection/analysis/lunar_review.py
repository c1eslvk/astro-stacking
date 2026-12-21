"""Lunar placement diagnostics. Never move a nominal ROI or select a winner."""

from dataclasses import dataclass, field, replace
from math import isclose

import numpy as np
from numpy.typing import NDArray

from ..domain import (
    ImageSize,
    Measurement,
    Reason,
    Region,
    RegionPurpose,
    RegistryStack,
    StackId,
)
from .contrast import PRIMARY, contrast
from .lunar import NOISE, SHARP, noise
from .metrics import MetricTrace
from .planetary import noise as nested_noise
from .planetary import sharpness
from .sharpness import Plane, intensity

OFFSETS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
METRICS = {SHARP: sharpness, NOISE: noise, PRIMARY: contrast}


def overlap(a: Region, b: Region) -> bool:
    return (
        a.x < b.x + b.width
        and b.x < a.x + a.width
        and a.y < b.y + b.height
        and b.y < a.y + a.height
    )


@dataclass
class Review:
    stack: StackId
    metric: str
    rectangle: Region
    mean: float
    endpoints: bool
    trials: dict[str, float] = field(default_factory=dict)
    deltas: dict[str, float] = field(default_factory=dict)
    reversals: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    offset: tuple[int, int] | None = None
    correlation: float | None = None


def alignment(
    reference: Plane, search: Plane
) -> tuple[tuple[int, int] | None, float | None]:
    """Integer translation of the tested patch relative to the reference."""
    base = reference - reference.mean()
    length = np.linalg.norm(base)
    if not length:
        return None, None
    peaks = []
    for y in range(9):
        for x in range(9):
            patch = search[y : y + 32, x : x + 32]
            centered = patch - patch.mean()
            norm = np.linalg.norm(centered)
            if norm:
                peaks.append(
                    (float(np.sum(base * centered) / (length * norm)), (x - 4, y - 4))
                )
    if not peaks:
        return None, None
    peaks.sort(reverse=True)
    best, shift = peaks[0]
    if len(peaks) > 1 and isclose(best, peaks[1][0], rel_tol=1e-12, abs_tol=1e-12):
        return None, best
    return shift, best


class LunarReview:
    """Hold only small search patches until the reference becomes available."""

    def __init__(self) -> None:
        self.search: dict[StackId, Plane] = {}
        self.reference: StackId | None = None
        self.rows: list[Review] = []

    def collect(
        self,
        stack: RegistryStack,
        pixels: NDArray[np.uint16],
        regions: tuple[Region, ...],
        measurements: list[Measurement],
    ) -> None:
        size = ImageSize(pixels.shape[1], pixels.shape[0])
        if stack.retained_percent == 100:
            self.reference = stack.id

        def read(rect: Region) -> Plane:
            return pixels[rect.slices(size)].astype(np.float64)

        controls = [r for r in regions if r.purpose == RegionPurpose.LUNAR_CONTROL]
        for m in measurements:
            if not m.available or m.metric_id not in METRICS:
                continue
            rect = next(r for r in regions if r.region_id == m.roi_id)
            source = read(rect)
            row = Review(
                stack.id,
                m.metric_id,
                rect,
                float(intensity(source).mean()),
                bool(np.any((source == 0) | (source == 65535))),
            )
            self.rows.append(row)
            if row.endpoints:
                row.flags.append("review_endpoint_codes")
            if m.metric_id == SHARP:
                if (
                    min(
                        rect.x,
                        rect.y,
                        size.width - rect.x - 32,
                        size.height - rect.y - 32,
                    )
                    >= 4
                ):
                    self.search[stack.id] = intensity(
                        read(
                            replace(
                                rect, x=rect.x - 4, y=rect.y - 4, width=40, height=40
                            )
                        )
                    )
                else:
                    row.flags.append("missing_search_margin")
            for label, (dx, dy) in OFFSETS.items():
                if (
                    rect.x + dx < 0
                    or rect.y + dy < 0
                    or rect.x + rect.width + dx > size.width
                    or rect.y + rect.height + dy > size.height
                ):
                    row.flags.append("unavailable_" + label)
                    continue
                moved = replace(rect, x=rect.x + dx, y=rect.y + dy)
                trace = METRICS[m.metric_id](read(moved), moved, {"window_px": 5})
                if isinstance(trace, MetricTrace):
                    row.trials[label] = trace.score
                else:
                    row.flags.append("unavailable_" + label)
            if m.metric_id == NOISE:
                central = nested_noise(source[4:12, 4:12], None, {})
                if isinstance(central, MetricTrace):
                    row.trials["center8"] = central.score
                else:
                    row.flags.append("unavailable_center8")
                if not controls:
                    row.flags.append("control_not_supplied")
                elif (
                    len(controls) != 1
                    or (controls[0].width, controls[0].height) != (16, 16)
                    or any(
                        overlap(controls[0], r)
                        for r in regions
                        if r.purpose
                        in (RegionPurpose.DETAIL, RegionPurpose.ON_OBJECT_NOISE)
                    )
                ):
                    row.flags.append("invalid_control")
                else:
                    alternate = noise(read(controls[0]), controls[0], {})
                    if isinstance(alternate, MetricTrace):
                        row.trials["control16"] = alternate.score
                    else:
                        row.flags.append("unavailable_control16")

    def finish(
        self, changes: dict[tuple[StackId, str], float | int | Reason]
    ) -> tuple[Review, ...]:
        references = {r.metric: r for r in self.rows if r.stack == self.reference}
        for row in self.rows:
            baseline = references.get(row.metric)
            if row.metric == SHARP:
                if self.reference in self.search and row.stack in self.search:
                    row.offset, row.correlation = alignment(
                        self.search[self.reference][4:36, 4:36], self.search[row.stack]
                    )
                    if row.offset != (0, 0):
                        row.flags.append("review_alignment")
                else:
                    row.flags.append("alignment_unavailable")
            delta = changes.get((row.stack, row.metric))
            if baseline is None or not isinstance(delta, (float, int)):
                row.flags.append("unavailable_reference_change")
                continue
            for key, value in row.trials.items():
                if key in baseline.trials:
                    diff = value - baseline.trials[key]
                    row.deltas[key] = diff
                    if diff * delta < 0:
                        row.reversals.append(key)
            if row.reversals:
                row.flags.append("review_sign_reversal")
        return tuple(self.rows)
