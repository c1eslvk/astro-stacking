from dataclasses import replace

import pytest

from astronomical_frame_selection.domain import (
    AnalysisPurpose,
    Eligibility,
    Finding,
    Measurement,
    Reason,
    RecordingId,
    StackId,
)

RECORDING = RecordingId("moon", "session-a", "rec-1")
STACK = StackId(RECORDING, "stack-1")


@pytest.fixture
def measurement() -> Measurement:
    return Measurement(
        stack=STACK,
        retained_percent=25,
        metric_id="test.signal",
        unit="count",
        roi_id="detail-1",
        outcome=4.125,
    )


def test_local_identifiers_preserve_hierarchy() -> None:
    assert STACK == StackId(RecordingId("moon", "session-a", "rec-1"), "stack-1")
    assert STACK != StackId(replace(RECORDING, session_id="session-b"), "stack-1")
    assert STACK != StackId(replace(RECORDING, object_id="saturn"), "stack-1")
    assert STACK != StackId(RECORDING, "stack-2")


def test_blank_identifiers_are_rejected() -> None:
    with pytest.raises(ValueError, match="recording_id"):
        RecordingId("moon", "session-a", " ")
    with pytest.raises(ValueError, match="stack_id"):
        StackId(RECORDING, "")


@pytest.mark.parametrize("value", [4.125, -0.5, 0.0])
def test_available_measurement(measurement: Measurement, value: float) -> None:
    result = replace(measurement, outcome=value)
    assert result.available
    assert result.outcome == value
    assert result.stack == STACK
    assert (result.metric_id, result.unit) == ("test.signal", "count")
    assert (result.retained_percent, result.roi_id) == (25, "detail-1")


def test_large_integer_outcome_remains_available_and_exact(
    measurement: Measurement,
) -> None:
    value = 10**400
    result = replace(measurement, outcome=value)
    assert result.available
    assert isinstance(result.outcome, int)
    assert result.outcome == value


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_non_finite_outcome(measurement: Measurement, value: float) -> None:
    result = replace(measurement, outcome=value)
    assert not result.available
    assert isinstance(result.outcome, Reason)
    assert result.outcome.code == "non_finite_result"
    assert result.outcome.explanation.strip()


def test_explicit_unavailability_retains_reason_and_identity(
    measurement: Measurement,
) -> None:
    reason = Reason("test_missing_roi", "The requested region is absent.")
    result = replace(measurement, outcome=reason)
    assert not result.available
    assert result.outcome == reason
    assert (result.stack, result.roi_id) == (STACK, "detail-1")


@pytest.mark.parametrize(
    ("code", "explanation"), [("", "Absent"), ("test_failure", " ")]
)
def test_reason_requires_code_and_explanation(code: str, explanation: str) -> None:
    with pytest.raises(ValueError):
        Reason(code, explanation)


def test_stack_summary_identifies_rule(measurement: Measurement) -> None:
    summary = replace(measurement, roi_id=None, aggregation_rule="test.mean")
    assert summary.aggregation_rule == "test.mean"
    with pytest.raises(ValueError, match="single ROI"):
        replace(measurement, aggregation_rule="test.mean")


@pytest.mark.parametrize("percent", [0, -1, 100.1, float("nan"), True])
def test_invalid_percentage(measurement: Measurement, percent: float) -> None:
    with pytest.raises(ValueError, match="retained_percent"):
        replace(measurement, retained_percent=percent)


def test_purpose_specific_exclusions_preserve_absolute_measurement(
    measurement: Measurement,
) -> None:
    reason = Reason("test_missing_reference", "The reference stack is missing.")
    finding = Finding(RECORDING, reason)
    paired = Eligibility(RECORDING, AnalysisPurpose.MAIN_PAIRED_COMPARISON, (finding,))
    absolute = Eligibility(RECORDING, AnalysisPurpose.AUXILIARY_ABSOLUTE)
    assert not paired.eligible
    assert paired.exclusions == (Finding(RECORDING, reason),)
    assert absolute.eligible
    assert measurement.available


def test_stack_finding_must_belong_to_recording() -> None:
    finding = Finding(STACK, Reason("test_bad_stack", "Stack cannot be measured."))
    decision = Eligibility(RECORDING, AnalysisPurpose.FULL_PARETO_FRONT, (finding,))
    assert not decision.eligible
    assert decision.exclusions[0].subject == STACK
    with pytest.raises(ValueError, match="different recording"):
        replace(decision, recording=replace(RECORDING, session_id="session-b"))
