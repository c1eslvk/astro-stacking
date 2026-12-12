from dataclasses import replace
from fractions import Fraction
from math import nextafter

import pytest

from astronomical_frame_selection.analysis.comparisons import Comparison, ParetoInputs
from astronomical_frame_selection.analysis.metrics import (
    MetricCatalog,
    MetricDefinition,
)
from astronomical_frame_selection.analysis.summaries import (
    RecordingEvidence,
    recording_front,
    summarize_objects,
    summarize_session,
)
from astronomical_frame_selection.domain import (
    AnalysisPurpose,
    DatasetRole,
    Eligibility,
    Finding,
    Measurement,
    Reason,
    RecordingId,
    StackId,
)

PERCENTAGES = (25, 50, 75, 100)
INPUTS = ParetoInputs("sharp", "noise")


def metrics():
    return MetricCatalog(
        MetricDefinition(key, key, "ADU", None, lambda *_: 0, {}, lambda _: None)
        for key in ("sharp", "noise")
    ).resolve({"sharp": {}, "noise": {}})


def evidence(
    name,
    *,
    sharp,
    noise,
    session="s1",
    role=DatasetRole.MAIN,
    object_id="moon",
    unavailable_front=False,
):
    rec = RecordingId(object_id, session, name)
    reference = StackId(rec, "100")
    paired = []
    for p, x, y in zip(PERCENTAGES, sharp, noise, strict=True):
        for metric, value, ref in (("sharp", x, sharp[-1]), ("noise", y, noise[-1])):
            measurement = Measurement(
                stack=StackId(rec, str(p)),
                retained_percent=p,
                metric_id=metric,
                unit="ADU",
                outcome=value,
                roi_id=f"{name}-{metric}",
            )
            diff = value if isinstance(value, Reason) else value - ref
            paired.append(Comparison(measurement, reference, diff))
    front_exclusions = (
        (Finding(rec, Reason("pareto_value_unavailable", "Unavailable noise.")),)
        if unavailable_front
        else ()
    )
    paired_exclusions = (
        (Finding(rec, Reason("pilot_recording", "Pilot.")),)
        if role == DatasetRole.PILOT
        else ()
    )
    return RecordingEvidence(
        recording=rec,
        role=role,
        comparisons=tuple(paired),
        eligibility=(
            Eligibility(rec, AnalysisPurpose.MAIN_PAIRED_COMPARISON, paired_exclusions),
            Eligibility(rec, AnalysisPurpose.FULL_PARETO_FRONT, front_exclusions),
        ),
        membership=()
        if unavailable_front
        else recording_front(rec, tuple(paired), INPUTS, PERCENTAGES),
    )


@pytest.mark.parametrize(
    ("sharp", "noise", "expected"),
    [
        ((3, 3, 3, 3), (2, 2, 2, 2), (True, True, True, True)),
        ((2, 3, 3, 1), (3, 3, 4, 1), (False, True, False, True)),
        ((1, nextafter(1.0, 2.0), 1, 0), (1, 1, 2, 0), (False, True, False, True)),
        ((2**53 + 1, float(2**53), 3, 3), (2, 2, 1, 1), (True, False, True, True)),
    ],
)
def test_unrounded_dominance(sharp, noise, expected):
    record = evidence("r", sharp=sharp, noise=noise)
    assert tuple(p.on_front for p in record.membership) == expected
    assert tuple(p.noise.tested.outcome for p in record.membership) == noise
    assert tuple(p.sharpness.tested.outcome for p in record.membership) == sharp


def test_paired_session_medians_and_object_evidence():
    # 25% values 1, 101, 2 have median 2. References 0, 100, 100 have
    # median 100. The three within-recording changes are +1, +1, -98.
    rows = [
        evidence(str(i), sharp=(x, ref, ref, ref), noise=(1, 1, 1, 1))
        for i, (x, ref) in enumerate(((1, 0), (101, 100), (2, 100)))
    ]
    rows.extend(
        evidence(str(i), sharp=(10, 0, 0, 0), noise=(2, 2, 2, 2), session="s2")
        for i in range(4)
    )
    rows.append(
        evidence("0", sharp=(1000, 1, 1, 1), noise=(1, 1, 1, 1), role=DatasetRole.PILOT)
    )
    rows.append(
        evidence("0", sharp=(30, 0, 0, 0), noise=(1, 1, 1, 1), object_id="saturn")
    )
    main, pilot, saturn = summarize_objects(
        rows, {r: PERCENTAGES for r in DatasetRole}, metrics()
    )
    assert (main.session_count, main.recording_count) == (2, 7)
    assert [
        (s.session_id, s.medians[0].median, s.medians[0].recording_count)
        for s in main.sessions
    ] == [("s1", 1, 3), ("s2", 10, 4)]
    assert [r.numerator for r in main.sessions[0].recurrence] == [2, 1, 1, 1]
    assert all(r.denominator == 3 for r in main.sessions[0].recurrence)
    assert (pilot.role, pilot.sessions[0].medians[0].median) == (DatasetRole.PILOT, 999)
    assert (saturn.object_id, saturn.sessions[0].medians[0].median) == ("saturn", 30)


def test_missing_metric_changes_only_its_median_and_front_denominator():
    row = evidence(
        "bad",
        sharp=(4, 3, 2, 1),
        noise=(Reason("missing_roi", "Missing noise"), 2, 2, 2),
        unavailable_front=True,
    )
    good = evidence("good", sharp=(2, 3, 2, 1), noise=(3, 3, 3, 3))
    session = summarize_session([row, good], PERCENTAGES, metrics())
    sharp, noise = session.medians[:2]
    assert (sharp.median, sharp.recording_count) == (2, 2)
    assert (noise.median, noise.contributors) == (0, (good.recording,))
    assert [f.reason.code for f in noise.exclusions] == ["missing_roi"]
    assert session.front_exclusions == (
        row.decision(AnalysisPurpose.FULL_PARETO_FRONT),
    )
    assert [(r.numerator, r.denominator, r.proportion) for r in session.recurrence] == [
        (0, 1, 0),
        (1, 1, 1),
        (0, 1, 0),
        (0, 1, 0),
    ]
    alone = summarize_session([row], PERCENTAGES, metrics())
    assert alone.recurrence[0].proportion.code == "no_eligible_fronts"
    assert alone.medians[1].median.code == "no_paired_values"


def test_repeated_regions_are_not_replicates():
    row = evidence("r", sharp=(4, 3, 2, 1), noise=(2, 2, 2, 2), unavailable_front=True)
    c = row.comparisons[0]
    row = replace(
        row,
        comparisons=(
            *row.comparisons,
            replace(c, tested=replace(c.tested, roi_id="extra")),
        ),
    )
    summary = summarize_session([row], PERCENTAGES, metrics())
    assert summary.medians[0].recording_count == 0
    assert summary.medians[0].exclusions[0].reason.code == "roi_aggregation_unset"
    assert summary.medians[1].recording_count == 1


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (10**400, 10**400 + 1, Fraction(2 * 10**400 + 1, 2)),
        (1e308, 1e308, 1e308),
    ],
)
def test_even_median_preserves_midpoint(first, second, expected):
    rows = [
        evidence(str(i), sharp=(x, 0, 0, 0), noise=(1, 1, 1, 1))
        for i, x in enumerate((first, second))
    ]
    assert summarize_session(rows, PERCENTAGES, metrics()).medians[0].median == expected


@pytest.mark.parametrize(
    "defect", ["foreign_recording", "missing_percentage", "duplicate_criterion"]
)
def test_front_rejects_inconsistent_recording_inputs(defect):
    row = evidence("r", sharp=(4, 3, 2, 1), noise=(1, 1, 1, 1))
    pairs = row.comparisons
    if defect == "foreign_recording":
        extra = evidence("foreign", sharp=(9, 8, 7, 6), noise=(1, 1, 1, 1))
        pairs = (*pairs, *extra.comparisons)
    elif defect == "missing_percentage":
        pairs = pairs[2:]
    else:
        pairs = (*pairs, pairs[1])
    with pytest.raises(ValueError):
        recording_front(row.recording, pairs, INPUTS, PERCENTAGES)


def test_recurrence_counts_only_eligible_recordings():
    row = evidence("r", sharp=(1, 2, 3, 4), noise=(1, 2, 3, 4))
    decision = replace(
        row.decision(AnalysisPurpose.FULL_PARETO_FRONT),
        exclusions=(Finding(row.recording, Reason("excluded", "Excluded recording.")),),
    )
    excluded = replace(
        row,
        eligibility=(row.decision(AnalysisPurpose.MAIN_PAIRED_COMPARISON), decision),
    )
    result = summarize_session([excluded], PERCENTAGES, metrics())
    assert all(r.numerator == r.denominator == 0 for r in result.recurrence)


def test_pilot_role_does_not_override_structural_exclusions():
    row = evidence(
        "pilot", sharp=(2, 3, 2, 1), noise=(1, 1, 1, 1), role=DatasetRole.PILOT
    )
    missing = Finding(
        row.recording, Reason("missing_variant", "Missing configured stack.")
    )
    paired = row.decision(AnalysisPurpose.MAIN_PAIRED_COMPARISON)
    excluded = replace(
        row,
        eligibility=(
            replace(paired, exclusions=(*paired.exclusions, missing)),
            replace(
                row.decision(AnalysisPurpose.FULL_PARETO_FRONT), exclusions=(missing,)
            ),
        ),
        membership=(),
    )
    result = summarize_session([excluded], PERCENTAGES, metrics())
    assert all(
        m.recording_count == 0 and m.exclusions == (missing,) for m in result.medians
    )
    assert all(r.proportion.code == "no_eligible_fronts" for r in result.recurrence)
