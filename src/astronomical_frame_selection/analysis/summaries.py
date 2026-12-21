"""Descriptive recording, session and object results for one resolved metric selection."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from ..domain import (
    AnalysisPurpose,
    DatasetRole,
    Eligibility,
    Finding,
    Reason,
    RecordingId,
)
from . import lunar
from .comparisons import Comparison, ParetoInputs
from .contrast import WINDOWS
from .metrics import ResolvedSelection

type Percentage = int | Decimal


@dataclass(frozen=True)
class ParetoPoint:
    sharpness: Comparison
    noise: Comparison
    on_front: bool


@dataclass(frozen=True, kw_only=True)
class RecordingEvidence:
    recording: RecordingId
    role: DatasetRole
    comparisons: tuple[Comparison, ...]
    eligibility: tuple[Eligibility, ...]
    membership: tuple[ParetoPoint, ...]

    def decision(self, purpose: AnalysisPurpose) -> Eligibility:
        return next(e for e in self.eligibility if e.purpose == purpose)


def recording_front(
    recording: RecordingId,
    comparisons: tuple[Comparison, ...],
    inputs: ParetoInputs,
    percentages: Sequence[Percentage],
) -> tuple[ParetoPoint, ...]:
    """Evaluate absolute criterion pairs after full-front eligibility has passed."""
    criteria = (inputs.sharpness, inputs.on_object_noise)
    rows = {}
    for comparison in comparisons:
        m = comparison.tested
        if m.stack.recording != recording:
            raise ValueError("front contains a measurement from another recording")
        if m.metric_id in criteria:
            key = (m.retained_percent, m.metric_id)
            if key in rows or not m.available:
                raise ValueError("front requires one finite value for each criterion")
            rows[key] = comparison
    if rows.keys() != {(p, key) for p in percentages for key in criteria}:
        raise ValueError("criterion rows do not cover the configured percentages")
    pairs = [
        (rows[p, inputs.sharpness], rows[p, inputs.on_object_noise])
        for p in percentages
    ]
    if any(sharp.tested.stack != noise.tested.stack for sharp, noise in pairs):
        raise ValueError("criterion measurements belong to different stacks")
    points = []
    for sharp, residual in pairs:
        x, y = sharp.tested.outcome, residual.tested.outcome
        dominated = any(
            other.tested.outcome >= x
            and other_noise.tested.outcome <= y
            and (other.tested.outcome > x or other_noise.tested.outcome < y)
            for other, other_noise in pairs
        )
        points.append(ParetoPoint(sharp, residual, not dominated))
    return tuple(points)


@dataclass(frozen=True)
class PairedMedian:
    percentage: Percentage
    metric_id: str
    unit: str
    median: int | float | Fraction | Reason
    values: tuple[int | float, ...]
    contributors: tuple[RecordingId, ...]
    exclusions: tuple[Finding, ...]

    @property
    def recording_count(self) -> int:
        return len(self.contributors)


@dataclass(frozen=True)
class Recurrence:
    percentage: Percentage
    numerator: int
    denominator: int

    @property
    def proportion(self) -> Fraction | Reason:
        if not self.denominator:
            return Reason("no_eligible_fronts", "No recording supplied a full front.")
        return Fraction(self.numerator, self.denominator)


@dataclass(frozen=True)
class SessionSummary:
    object_id: str
    session_id: str
    role: DatasetRole
    recordings: tuple[RecordingId, ...]
    medians: tuple[PairedMedian, ...]
    recurrence: tuple[Recurrence, ...]
    front_exclusions: tuple[Eligibility, ...]


@dataclass(frozen=True)
class ObjectSummary:
    object_id: str
    role: DatasetRole
    sessions: tuple[SessionSummary, ...]

    @property
    def session_count(self) -> int:
        return len(self.sessions)

    @property
    def recording_count(self) -> int:
        return sum(len(s.recordings) for s in self.sessions)


def _median(values: list[int | float]) -> int | float | Fraction | Reason:
    if not values:
        return Reason("no_paired_values", "No recording contributed a paired value.")
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    midpoint = (Fraction(ordered[middle - 1]) + Fraction(ordered[middle])) / 2
    return midpoint.numerator if midpoint.denominator == 1 else midpoint


def _paired_median(
    records: Sequence[RecordingEvidence],
    percentage: Percentage,
    metric_id: str,
    unit: str,
) -> PairedMedian:
    contributors = []
    values = []
    exclusions = []
    for record in records:
        decision = record.decision(AnalysisPurpose.MAIN_PAIRED_COMPARISON)
        # Within the separate pilot cohort, only its role exclusion is inapplicable.
        blocked = [
            f
            for f in decision.exclusions
            if not (
                record.role == DatasetRole.PILOT and f.reason.code == "pilot_recording"
            )
        ]
        if blocked:
            exclusions.extend(blocked)
            continue
        rows = [
            c
            for c in record.comparisons
            if c.tested.metric_id == metric_id
            and c.tested.retained_percent == percentage
        ]
        if metric_id in (lunar.SHARP, lunar.NOISE) and any(
            c.tested.metric_id == metric_id and isinstance(c.difference, Reason)
            for c in record.comparisons
        ):
            reason = Reason(
                "incomplete_lunar_series",
                "A lunar setting is unavailable for this metric.",
            )
        elif metric_id in WINDOWS and any(
            c.tested.metric_id == metric_id and isinstance(c.difference, Reason)
            for c in record.comparisons
        ):
            reason = Reason(
                "incomplete_contrast_series",
                "A contrast setting is unavailable at this window size.",
            )
        elif len(rows) > 1:
            reason = Reason(
                "roi_aggregation_unset",
                "Multiple ROI values require an approved recording-level aggregation.",
            )
        elif not rows:
            reason = Reason(
                "missing_comparison", "No paired row for this metric and percentage."
            )
        elif isinstance(rows[0].difference, Reason):
            reason = rows[0].difference
        else:
            contributors.append(record.recording)
            values.append(rows[0].difference)
            continue
        exclusions.append(Finding(record.recording, reason))
    return PairedMedian(
        percentage,
        metric_id,
        unit,
        _median(values),
        tuple(values),
        tuple(contributors),
        tuple(exclusions),
    )


def summarize_session(
    records: Sequence[RecordingEvidence],
    percentages: Sequence[Percentage],
    metrics: ResolvedSelection,
) -> SessionSummary:
    """Summarize selected recordings from one object, session, role and run."""
    first = records[0]
    group = (first.recording.object_id, first.recording.session_id, first.role)
    if any(
        (r.recording.object_id, r.recording.session_id, r.role) != group
        for r in records
    ):
        raise ValueError("session summary requires one object, session and role")
    ids = tuple(r.recording for r in records)
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate recording in session summary")
    medians = tuple(
        _paired_median(records, p, m.definition.implementation_id, m.definition.unit)
        for p in percentages
        for m in metrics
    )
    excluded = []
    occurrences = defaultdict(int)
    for record in records:
        decision = record.decision(AnalysisPurpose.FULL_PARETO_FRONT)
        if not decision.eligible:
            excluded.append(decision)
            continue
        for point in record.membership:
            if point.on_front:
                occurrences[point.sharpness.tested.retained_percent] += 1
    recurrence = tuple(
        Recurrence(p, occurrences[p], len(records) - len(excluded)) for p in percentages
    )
    return SessionSummary(*group, ids, medians, recurrence, tuple(excluded))


def summarize_objects(
    records: Sequence[RecordingEvidence],
    expected: Mapping[DatasetRole, Sequence[Percentage]],
    metrics: ResolvedSelection,
) -> tuple[ObjectSummary, ...]:
    """Retain the individual session summaries within each object and dataset role."""
    grouped = defaultdict(list)
    for record in records:
        grouped[
            record.recording.object_id, record.role, record.recording.session_id
        ].append(record)
    objects = defaultdict(list)
    for (object_id, role, _), group in grouped.items():
        objects[object_id, role].append(
            summarize_session(group, expected[role], metrics)
        )
    return tuple(
        ObjectSummary(object_id, role, tuple(sessions))
        for (object_id, role), sessions in objects.items()
    )
