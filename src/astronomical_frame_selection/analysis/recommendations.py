"""A24 decisions on immutable, verified per-recording scores."""

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from math import isfinite
from pathlib import Path

from ..domain import RecordingId

SENSITIVITY = (0, 1, 2, 5, 10)
DEFAULT = 5


class Strategy(StrEnum):
    BALANCED = "balanced"
    SHARP = "maximum-sharpness"
    QUIET = "minimum-noise"


@dataclass(frozen=True)
class Point:
    stack: str
    percentage: str
    sharpness: float
    noise: float
    front: bool
    digest: str = ""
    path: Path | None = None


@dataclass(frozen=True)
class Candidates:
    run_id: str
    recording: RecordingId
    role: str
    points: tuple[Point, ...] = ()
    exclusion: str = ""


@dataclass(frozen=True)
class Decision:
    winners: tuple[Point, ...]
    reason: str
    baseline: Point | None = None

    def tradeoff(self, point: Point) -> tuple[float | None, float]:
        """S loss (%) and signed N change (code) versus the sharpest choice."""
        if self.baseline is None:
            raise ValueError("No baseline")
        s = self.baseline.sharpness
        return (
            (s - point.sharpness) / s * 100 if s else None,
            point.noise - self.baseline.noise,
        )


def on_front(p: Point, points: tuple[Point, ...]) -> bool:
    return not any(
        q.sharpness >= p.sharpness
        and q.noise <= p.noise
        and (q.sharpness > p.sharpness or q.noise < p.noise)
        for q in points
    )


def valid_front(points: tuple[Point, ...]) -> bool:
    """Check stored membership without changing or repairing the front."""
    if not points or len({p.stack for p in points}) != len(points):
        return False
    if any(
        not p.stack or type(v) not in (int, float) or not isfinite(v) or v < 0
        for p in points
        for v in (p.sharpness, p.noise)
    ):
        return False
    for p in points:
        dominated = not on_front(p, points)
        if type(p.front) is not bool or p.front == dominated:
            return False
    return True


def recommend(
    group: Candidates,
    strategy: Strategy = Strategy.BALANCED,
    tolerance: float = DEFAULT,
) -> Decision:
    if not 0 <= tolerance <= 100:
        raise ValueError("Tolerance must be between 0 and 100 percent.")
    if group.exclusion:
        return Decision((), group.exclusion)
    if not valid_front(group.points):
        return Decision((), "Missing or inconsistent scores or Pareto membership.")
    front = [p for p in group.points if p.front]
    best = max(front, key=lambda p: (p.sharpness, -p.noise))
    match strategy:
        case Strategy.SHARP:
            pick = best
            reason = "Highest S, then lowest N"
        case Strategy.QUIET:
            pick = min(front, key=lambda p: (p.noise, -p.sharpness))
            reason = "Lowest N, then highest S"
        case Strategy.BALANCED:
            # Exact stored binary scores and decimal preference, inclusive at equality.
            floor = Fraction(best.sharpness) * (100 - Fraction(str(tolerance))) / 100
            pick = min(
                (p for p in front if p.sharpness >= floor), key=lambda p: p.noise
            )
            reason = f"Lowest N within {tolerance}% loss of maximum S (inclusive)"
        case _:
            raise ValueError("Unknown strategy")
    winners = tuple(
        p for p in front if (p.sharpness, p.noise) == (pick.sharpness, pick.noise)
    )
    if len(front) == 1:
        reason += ". Only non-dominated stack"
    if len(winners) > 1:
        reason += ". Exact tie, all retained"
    return Decision(winners, reason, best)
