"""Recording-level differences and eligibility from completed absolute measurements."""

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from ..domain import (
    AnalysisPurpose,
    DatasetRole,
    Eligibility,
    Finding,
    Measurement,
    Reason,
    RegistryRecording,
    StackId,
    VariantFinding,
)


@dataclass(frozen=True)
class Comparison:
    tested: Measurement
    reference: StackId | None
    difference: int | float | Reason


@dataclass(frozen=True)
class ParetoInputs:
    sharpness: str
    on_object_noise: str


def _difference(tested: int | float, baseline: int | float) -> int | float | Reason:
    if isinstance(tested, int) != isinstance(baseline, int):
        # Preserve both operands through subtraction before rounding a fractional result.
        exact = Fraction(tested) - Fraction(baseline)
        if exact.denominator == 1:
            return exact.numerator
        try:
            return float(exact)
        except OverflowError:
            return Reason(
                "non_finite_difference",
                "The fractional difference exceeds the finite float range.",
            )
    change = tested - baseline
    if isinstance(change, float) and not isfinite(change):
        return Reason("non_finite_difference", "The paired difference is not finite.")
    return change


def compare_recording(
    recording: RegistryRecording, measurements: tuple[Measurement, ...], verified: bool
) -> tuple[Comparison, ...]:
    if any(m.stack.recording != recording.id for m in measurements):
        raise ValueError("measurement belongs to a different recording")
    references = [s.id for s in recording.stacks if s.retained_percent == 100]
    reference = references[0] if len(references) == 1 else None
    values = {
        (m.metric_id, m.roi_id, m.aggregation_rule): m.outcome
        for m in measurements
        if m.stack == reference and m.retained_percent == 100
    }
    comparisons = []
    for tested in measurements:
        baseline = values.get(
            (tested.metric_id, tested.roi_id, tested.aggregation_rule)
        )
        if baseline is None:
            change = Reason(
                "reference_unavailable",
                "No matching usable 100% reference measurement.",
            )
        elif isinstance(tested.outcome, Reason):
            change = tested.outcome
        elif isinstance(baseline, Reason):
            change = baseline
        elif not verified:
            change = Reason(
                "unverified_roi", "ROI correspondence has not been verified."
            )
        else:
            change = _difference(tested.outcome, baseline)
        comparisons.append(Comparison(tested, reference, change))
    return tuple(comparisons)


def recording_eligibility(
    recording: RegistryRecording,
    findings: tuple[Finding | VariantFinding, ...],
    measurements: tuple[Measurement, ...],
    comparisons: tuple[Comparison, ...],
    pareto: ParetoInputs | None,
) -> tuple[Eligibility, ...]:
    """Evaluate complete-set admission independently of individual metric missingness."""
    structural = []
    for finding in findings:
        if isinstance(finding, Finding):
            structural.append(finding)
        else:
            subjects = [s.id for s in finding.sources] or [recording.id]
            structural.extend(Finding(subject, finding.reason) for subject in subjects)
    absolute = []
    if not any(m.available for m in measurements):
        absolute.append(
            Finding(
                recording.id,
                Reason("no_absolute_values", "No available absolute measurement."),
            )
        )
    paired = structural.copy()
    if recording.role != DatasetRole.MAIN:
        paired.append(
            Finding(
                recording.id,
                Reason(
                    "pilot_recording", "Pilot data are separate from the main study."
                ),
            )
        )
    if not any(
        c.tested.retained_percent != 100 and not isinstance(c.difference, Reason)
        for c in comparisons
    ):
        paired.append(
            Finding(
                recording.id,
                Reason("no_paired_changes", "No available non-reference change."),
            )
        )
    front = structural.copy()
    for comparison in comparisons:
        reason = comparison.difference
        if isinstance(reason, Reason) and reason.code == "verification_failed":
            front.append(Finding(comparison.tested.stack, reason))
    if pareto is None:
        front.append(
            Finding(
                recording.id,
                Reason("pareto_inputs_unset", "No Pareto implementations selected."),
            )
        )
    else:
        for stack in recording.stacks:
            for key in (pareto.sharpness, pareto.on_object_noise):
                rows = [
                    m
                    for m in measurements
                    if m.stack == stack.id and m.metric_id == key
                ]
                if len(rows) != 1 or not rows[0].available:
                    front.append(
                        Finding(
                            stack.id,
                            Reason(
                                "pareto_value_unavailable",
                                f"{key} requires one available criterion value.",
                            ),
                        )
                    )
    return (
        Eligibility(recording.id, AnalysisPurpose.AUXILIARY_ABSOLUTE, tuple(absolute)),
        Eligibility(
            recording.id, AnalysisPurpose.MAIN_PAIRED_COMPARISON, tuple(paired)
        ),
        Eligibility(recording.id, AnalysisPurpose.FULL_PARETO_FRONT, tuple(front)),
    )
