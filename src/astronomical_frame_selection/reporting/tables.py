"""Long-form views shared by historical records, CSV files and figures."""

import csv
import json
from dataclasses import asdict, is_dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from ..analysis.contrast import PRIMARY, WINDOWS
from ..domain import Measurement, Reason
from ..verification.planetary import ContrastVerification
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


CONTRAST_COLUMNS = "window_px scale windows minimum_mean zero_rgb maximum_rgb review_endpoints contrast_ratio delta_ratio".split()


def columns(name: str, rows: list[Row]) -> list[str]:
    fields = COLUMNS[name].split()
    if name == "measurements" and any("window_px" in row for row in rows):
        fields.extend(CONTRAST_COLUMNS)
    return fields


def build_tables(run_id: str, run: RunResult) -> Tables:
    tables: Tables = {name: [] for name in COLUMNS}
    for record in run.recordings:
        group = dict(run_id=run_id, **asdict(record.recording), role=record.role)
        checks = {
            (c.stack, c.metric_id): c
            for c in record.verification
            if isinstance(c, ContrastVerification)
        }
        changes = {
            (c.tested.stack, c.tested.metric_id): c.difference
            for c in record.comparisons
        }
        for measurement in record.measurements:
            key = sample_key(group, measurement)
            if measurement.metric_id in WINDOWS:
                identity = (measurement.stack, measurement.metric_id)
                check = checks.get(identity)
                stage = check.stages.get("window_ratios") if check else None
                change = changes.get(identity)
                key.update(
                    window_px=WINDOWS[measurement.metric_id],
                    scale="primary"
                    if measurement.metric_id == PRIMARY
                    else "sensitivity",
                    windows=stage.count if stage else None,
                    minimum_mean=check.minimum_mean if check else None,
                    zero_rgb=check.zero_rgb if check else None,
                    maximum_rgb=check.maximum_rgb if check else None,
                    review_endpoints=any(check.zero_rgb + check.maximum_rgb)
                    if check
                    else None,
                    contrast_ratio=measurement.outcome
                    if measurement.available
                    else None,
                    delta_ratio=None if isinstance(change, Reason) else change,
                )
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
            for recurrence in (
                session.recurrence
                if not any(m.metric_id in WINDOWS for m in session.medians)
                else ()
            ):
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
        writer = csv.DictWriter(stream, fieldnames=columns(name, rows))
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
