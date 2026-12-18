"""Long-form views shared by historical records, CSV files and figures."""

import csv
import json
from dataclasses import asdict, is_dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from ..domain import Measurement, Reason
from ..workflow import RunResult

type Row = dict[str, object]
type Tables = dict[str, list[Row]]

GROUP = "run_id object_id session_id role"
RECORD = GROUP + " recording_id"
SAMPLE = RECORD + " stack_id percentage metric_id unit roi_id aggregation_rule"
VALUE = " value status reason explanation"
SUMMARY = (
    GROUP
    + " statistic percentage metric_id unit count numerator minimum maximum positive negative zero contributors exclusions"
    + VALUE
)
COLUMNS = {
    "measurements": SAMPLE + VALUE,
    "comparisons": SAMPLE + " reference_stack_id" + VALUE,
    "eligibility": RECORD + " purpose eligible exclusions",
    "pareto": RECORD
    + " stack_id percentage sharpness_id sharpness_unit sharpness_roi sharpness noise_id noise_unit noise_roi noise on_front",
    "sessions": SUMMARY,
    "objects": SUMMARY + " session_count selected_recording_count",
}


def encode(value: object) -> object:
    if isinstance(value, (Decimal, Path)):
        return str(value)
    if isinstance(value, Fraction):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    raise TypeError(f"Unsupported run value: {type(value)}")


def outcome(value: int | float | Fraction | Reason) -> Row:
    if isinstance(value, Reason):
        return dict(
            value=None,
            status="unavailable",
            reason=value.code,
            explanation=value.explanation,
        )
    return dict(value=value, status="available", reason=None, explanation=None)


def sample_key(group: Row, measurement: Measurement) -> Row:
    return dict(
        **group,
        stack_id=measurement.stack.stack_id,
        percentage=measurement.retained_percent,
        metric_id=measurement.metric_id,
        unit=measurement.unit,
        roi_id=measurement.roi_id,
        aggregation_rule=measurement.aggregation_rule,
    )


def build_tables(run_id: str, run: RunResult) -> Tables:
    tables: Tables = {name: [] for name in COLUMNS}
    for record in run.recordings:
        group = dict(run_id=run_id, **asdict(record.recording), role=record.role)
        for measurement in record.measurements:
            key = sample_key(group, measurement)
            tables["measurements"].append(key | outcome(measurement.outcome))
        for comparison in record.comparisons:
            tested = comparison.tested
            tables["comparisons"].append(
                dict(
                    **sample_key(group, tested),
                    reference_stack_id=comparison.reference.stack_id
                    if comparison.reference
                    else None,
                    **outcome(comparison.difference),
                )
            )
        for decision in record.eligibility:
            tables["eligibility"].append(
                dict(
                    **group,
                    purpose=decision.purpose,
                    eligible=decision.eligible,
                    exclusions=decision.exclusions,
                )
            )
        for point in record.membership:
            sharp, noise = point.sharpness.tested, point.noise.tested
            tables["pareto"].append(
                dict(
                    **group,
                    stack_id=sharp.stack.stack_id,
                    percentage=sharp.retained_percent,
                    sharpness_id=sharp.metric_id,
                    sharpness_unit=sharp.unit,
                    sharpness_roi=sharp.roi_id,
                    sharpness=sharp.outcome,
                    noise_id=noise.metric_id,
                    noise_unit=noise.unit,
                    noise_roi=noise.roi_id,
                    noise=noise.outcome,
                    on_front=point.on_front,
                )
            )

    for obj in run.objects or ():
        for session in obj.sessions:
            group = dict(
                run_id=run_id,
                object_id=obj.object_id,
                session_id=session.session_id,
                role=obj.role,
            )
            rows = []
            for median in session.medians:
                rows.append(
                    dict(
                        **group,
                        statistic="median_change",
                        percentage=median.percentage,
                        metric_id=median.metric_id,
                        unit=median.unit,
                        count=median.recording_count,
                        minimum=min(median.values, default=None),
                        maximum=max(median.values, default=None),
                        positive=sum(v > 0 for v in median.values)
                        if median.values
                        else None,
                        negative=sum(v < 0 for v in median.values)
                        if median.values
                        else None,
                        zero=sum(v == 0 for v in median.values)
                        if median.values
                        else None,
                        numerator=None,
                        contributors=median.contributors,
                        exclusions=median.exclusions,
                        **outcome(median.median),
                    )
                )
            excluded = {e.recording for e in session.front_exclusions}
            for recurrence in session.recurrence:
                rows.append(
                    dict(
                        **group,
                        statistic="recurrence",
                        percentage=recurrence.percentage,
                        metric_id=None,
                        unit="proportion",
                        count=recurrence.denominator,
                        numerator=recurrence.numerator,
                        minimum=None,
                        maximum=None,
                        positive=None,
                        negative=None,
                        zero=None,
                        contributors=[
                            r for r in session.recordings if r not in excluded
                        ],
                        exclusions=session.front_exclusions,
                        **outcome(recurrence.proportion),
                    )
                )
            tables["sessions"].extend(rows)
            tables["objects"].extend(
                dict(
                    row,
                    session_count=obj.session_count,
                    selected_recording_count=obj.recording_count,
                )
                for row in rows
            )
    return tables


def write_csv(path: Path, name: str, rows: list[Row]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS[name].split())
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, default=encode, allow_nan=False)
                    if isinstance(value, (list, tuple))
                    else value
                    for key, value in row.items()
                }
            )
