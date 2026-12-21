"""Adapt format-1 snapshots and verified D74 publications without reading pixels."""

from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..analysis.planetary import NOISE_ID, SHARPNESS_ID
from ..analysis.recommendations import Candidates, Point
from ..domain import RecordingId
from .history import HistoricalStudy


def _complete(points: tuple[Point, ...], expected: list) -> None:
    configured = sorted(Decimal(str(value)) for value in expected)
    if (
        100 not in configured
        or len(set(configured)) != len(configured)
        or sorted(Decimal(p.percentage) for p in points) != configured
    ):
        raise ValueError("Incomplete or duplicate retention settings.")


def _supported(key: RecordingId, role: str) -> None:
    if key.object_id.casefold() == "moon":
        raise ValueError(
            "Lunar recommendations await scientific validation. Only main Jupiter and Saturn recordings are eligible."
        )
    if key.object_id.casefold() not in ("jupiter", "saturn") or role != "main":
        raise ValueError(
            "Only main Jupiter and Saturn recordings have approved measurements."
        )


def _native_points(saved: dict, record: dict, tables: dict) -> tuple[Point, ...]:
    if saved["status"] != "complete":
        raise ValueError("Incomplete run.")
    checks = record.get("verification", [])
    for check in checks:
        if check["failure"] is not None:
            raise ValueError("Failed verification: " + check["failure"]["explanation"])
    eligible = [r for r in tables["eligibility"] if r["purpose"] == "full_pareto_front"]
    if (
        len(eligible) != 1
        or eligible[0]["eligible"] is not True
        or eligible[0]["exclusions"]
    ):
        reasons = sorted(
            {r["reason"] for r in tables["measurements"] if r.get("reason")}
            | {
                finding["reason"]["explanation"]
                for entry in eligible
                for finding in entry["exclusions"]
            }
        )
        raise ValueError("No complete eligible planetary front. " + ", ".join(reasons))
    headers = {h["stack"]["id"]["stack_id"]: h for h in record["inspection"]["headers"]}
    verified = {(v["stack"]["stack_id"], v["metric_id"]): v for v in checks}
    points = []
    for row in tables["pareto"]:
        stack = row["stack_id"]
        item = headers[stack]
        if str(item["stack"]["retained_percent"]) != str(row["percentage"]):
            raise ValueError("Stack retention mismatch.")
        for field, metric, unit in (
            ("sharpness", SHARPNESS_ID, "code^2/px^2"),
            ("noise", NOISE_ID, "code"),
        ):
            check = verified.get((stack, metric))
            if (
                not check
                or check["stack"]["recording"] != record["recording"]
                or check["primary"] != row[field]
                or check["primary_delta"] is None
                or check["independent"] is None
                or check["independent_delta"] is None
                or check["roi_id"] != row[field + "_roi"]
                or row[field + "_id"] != metric
                or row[field + "_unit"] != unit
            ):
                raise ValueError(
                    f"Missing or inconsistent {field} verification for {stack}."
                )
            for table, value in (
                ("measurements", check["primary"]),
                ("comparisons", check["primary_delta"]),
            ):
                matches = [
                    r
                    for r in tables[table]
                    if r["stack_id"] == stack and r["metric_id"] == metric
                ]
                if (
                    len(matches) != 1
                    or matches[0]["status"] != "available"
                    or matches[0]["value"] != value
                ):
                    raise ValueError(f"Missing or inconsistent {table} for {stack}.")
        points.append(
            Point(
                stack,
                str(row["percentage"]),
                row["sharpness"],
                row["noise"],
                row["on_front"],
                item["header"]["sha256"],
                Path(item["stack"]["path"]),
            )
        )
    _complete(
        tuple(points), saved["settings"]["registry"]["expected_percentages"]["main"]
    )
    if len(checks) != 2 * len(points) or len(headers) != len(points):
        raise ValueError("Incomplete verification or input inventory.")
    return tuple(points)


def from_snapshot(saved: dict) -> list[Candidates]:
    groups = []
    for record in saved["recordings"]:
        key = RecordingId(**record["recording"])
        role = record.get("role", "unknown")
        run = saved["run_id"]
        try:
            _supported(key, role)
            identity = dict(record["recording"], role=role, run_id=run)
            tables = {
                name: [
                    row
                    for row in saved["tables"].get(name, [])
                    if all(row.get(k) == v for k, v in identity.items())
                ]
                for name in ("measurements", "comparisons", "eligibility", "pareto")
            }
            groups.append(
                Candidates(run, key, role, _native_points(saved, record, tables))
            )
        except (KeyError, TypeError, ValueError, InvalidOperation) as error:
            groups.append(Candidates(run, key, role, exclusion=f"Unavailable: {error}"))
    return groups


def from_history(study: HistoricalStudy) -> list[Candidates]:
    rows = defaultdict(list)
    for row in study.tables["scores"]:
        rows[
            RecordingId(
                row.get("planet", "?"),
                row.get("session", "?"),
                row.get("recording", "?"),
            )
        ].append(row)
    groups = []
    run = study.manifest["run"]
    for key, scores in rows.items():
        try:
            _supported(key, "main")
            if any(
                r["status"] != "verified"
                or r["sharpness_unit"] != "code^2/px^2"
                or r["noise_unit"] != "code"
                or r["run_id"] != run
                for r in scores
            ):
                raise ValueError("Unverified scores or unexpected units.")
            points = tuple(
                Point(
                    r["stack"],
                    r["percent"],
                    float(r["sharpness"]),
                    float(r["noise"]),
                    {"True": True, "False": False}[r["pareto"]],
                    r["tiff_sha256"],
                )
                for r in scores
            )
            _complete(points, study.start["config"]["percentages"])
            groups.append(Candidates(run, key, "main", points))
        except (KeyError, TypeError, ValueError, InvalidOperation) as error:
            groups.append(
                Candidates(
                    run, key, "main", exclusion=f"Unavailable D74 evidence: {error}"
                )
            )
    return groups
