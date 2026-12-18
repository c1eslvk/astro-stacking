"""Explicit offline verification of a separately authorized D49 or D60 run."""

import json
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from ..analysis.metrics import MetricCatalog
from ..analysis.noise import NOISE
from ..analysis.sharpness import SHARPNESS
from ..domain import ImageSize, RecordingId, RegionPurpose, Registry, RegistryRecording
from ..reporting.tables import encode
from ..runs import configuration, read_run
from ..storage.inspection import SourceIndex, inspect_recording_inputs
from ..storage.tiff import StackReadError, decode_tiff
from ..workflow import prepare_run
from . import noise, scalar
from .checks import Checks, allowance, change_limit, replay, replay_noise
from .evidence import Sources, capture_sources, digest, publish

# Independent D38/D39 geometry and saved review scope from the Step 38 audit.
SUPPORT = {
    RecordingId("jupiter", "night-20261114", "DSCF5602"): (
        (220, 216, 14, 16),
        "16a9e12ce342f4fb9c0f1666bc407c5f084a21b87ba2086223abc99c5c31f050",
    ),
    RecordingId("saturn", "night-20261114", "DSCF5574"): (
        (229, 215, 10, 12),
        "cb2a4a4d5f458171a958c2a86382457c4a1c02a1cb84b069ca78c3c06331f722",
    ),
}
CANDIDATES = {
    scalar.LAPLACIAN: ("code^2/px^4", ("intensity", "laplacian")),
    scalar.GRADIENT: ("code^2/px^2", ("intensity", "gaussian", "smoothed", "gx", "gy")),
}
NOISE_RECTANGLES = {
    RecordingId("jupiter", "night-20261114", "DSCF5602"): (210, 221, 8, 8),
    RecordingId("saturn", "night-20261114", "DSCF5574"): (221, 220, 8, 8),
}
NOISE_CANDIDATES = {
    noise.PLANE: (
        "code",
        ("intensity", "intercept", "slope_x", "slope_y", "residual", "rss"),
    ),
    noise.HAAR: ("code", ("intensity", "hh", "hh_median", "deviation", "mad")),
}


def _row(
    checks: Checks, key: dict, rows: list[dict], unit: str, reference: str | None = None
) -> float | str:
    stage = "measurement" if reference is None else "comparison"
    matches = [
        row
        for row in rows
        if all(row[k] == v for k, v in key.items() if k != "percentage")
    ]
    checks.compare(key, stage + "_rows", len(matches), 1)
    if len(matches) != 1:
        return "missing_row" if not matches else "duplicate_rows"
    row = matches[0]
    checks.compare(
        key,
        stage + "_identity",
        [
            str(row["percentage"]),
            row["unit"],
            row["role"],
            row["aggregation_rule"],
            row.get("reference_stack_id"),
        ],
        [str(key["percentage"]), unit, "pilot", None, reference],
    )
    if row["status"] == "unavailable":
        return row["reason"]
    checks.compare(key, stage + "_reason", row["reason"], None)
    if type(row["value"]) is not float:
        checks.compare(key, stage + "_type", type(row["value"]).__name__, "float")
        return "invalid_value_type"
    return row["value"]


def _finding(record: dict, stack_id: str) -> str:
    for finding in record["findings"]:
        if finding.get("subject") == {
            "recording": record["recording"],
            "stack_id": stack_id,
        } or any(
            s["id"]["stack_id"] == stack_id
            and s["id"]["recording"] == record["recording"]
            for s in finding.get("sources", [])
        ):
            return finding["reason"]["code"]
    return "missing_row"


def _changes(checks: Checks, run: dict, results: list[dict], reference: str) -> None:
    for item in results:
        key = item["key"]
        unit = (NOISE_CANDIDATES if checks.noise else CANDIDATES)[key["metric_id"]][0]
        ref = next(
            r
            for r in results
            if r["key"]["stack_id"] == reference
            and r["key"]["metric_id"] == key["metric_id"]
        )
        if item["absent"]:
            continue
        saved = _row(checks, key, run["tables"]["comparisons"], unit, reference)
        a, b = item["production"], item["independent"]
        ra, rb = ref["production"], ref["independent"]
        if ref["absent"]:
            checks.compare(key, "change_status", saved, "reference_unavailable")
        elif isinstance(b, str) or isinstance(rb, str):
            checks.compare(key, "change_status", saved, b if isinstance(b, str) else rb)
        elif isinstance(a, float) and isinstance(ra, float):
            checks.compare(key, "subtraction", saved, a - ra, unit=unit)
            if isinstance(saved, float):
                checks.compare(
                    key,
                    "change",
                    saved,
                    b - rb,
                    unit=unit,
                    limit=change_limit(a, ra, b, rb, checks.limits),
                )
        else:
            checks.compare(key, "change_status", saved, b - rb, unit=unit)


def _record(
    checks: Checks,
    run: dict,
    record: dict,
    rec: RegistryRecording,
    registry: Registry,
    source_index: SourceIndex,
) -> list[dict]:
    rectangle, scope = SUPPORT[rec.id]
    candidates = NOISE_CANDIDATES if checks.noise else CANDIDATES
    purpose = RegionPurpose.ON_OBJECT_NOISE if checks.noise else RegionPurpose.DETAIL
    roi_id = "noise" if checks.noise else "detail"
    if checks.noise:
        rectangle = NOISE_RECTANGLES[rec.id]
    identity = asdict(rec.id)
    inspection = inspect_recording_inputs(registry, rec, source_index=source_index)
    saved = {"warnings": [], **record["inspection"]}
    checks.compare(
        identity,
        "inspection",
        saved,
        json.loads(json.dumps(inspection, default=encode)),
    )
    checks.compare(identity, "role", record["role"], "pilot")
    checks.compare(identity, "review", inspection.review_scope_sha256, scope)
    regions = (
        [r for r in inspection.roi.regions if r.purpose == purpose]
        if inspection.roi
        else []
    )
    checks.compare(
        identity,
        "geometry",
        [(r.region_id, r.x, r.y, r.width, r.height) for r in regions],
        [(roi_id, *rectangle)],
    )
    approved = (
        inspection.verified
        and inspection.review_scope_sha256 == scope
        and len(regions) == 1
        and regions[0].region_id == roi_id
        and (regions[0].x, regions[0].y, regions[0].width, regions[0].height)
        == rectangle
    )
    reference = next(s.id.stack_id for s in rec.stacks if s.retained_percent == 100)
    results = []
    for stack in rec.stacks:
        sid = stack.id.stack_id
        base = dict(
            **identity,
            stack_id=sid,
            percentage=stack.retained_percent,
            roi_id=roi_id,
        )
        header = next(
            (h.header for h in inspection.headers if h.stack.id == stack.id), None
        )
        failure = None
        if header is None:
            failure = next(
                (
                    f.reason.code
                    for f in inspection.findings
                    if getattr(f, "subject", None) == stack.id
                    or stack in getattr(f, "sources", ())
                ),
                "missing_input",
            )
        elif not approved:
            failure = next(
                (
                    f.reason.code
                    for f in inspection.findings
                    if f.reason.code in ("invalid_roi", "missing_roi", "unverified_roi")
                ),
                "incomplete_support",
            )
        elif checks.noise and header.size != ImageSize(448, 448):
            failure = "incompatible_geometry"
        else:
            declared = stack.metadata.get("tiff_sha256")
            checks.compare(
                base,
                "input_sha256",
                header.sha256,
                declared.lower() if isinstance(declared, str) else declared,
            )
            try:
                rgb = decode_tiff(stack.path, expected_sha256=header.sha256)
            except StackReadError as error:
                failure = error.reason.code
            else:
                if checks.noise:
                    independent = noise.calculate(rgb, rectangle)
                else:
                    independent = scalar.calculate(rgb, rectangle)
                    production = replay(rgb, regions[0])
        for metric, (unit, stages) in candidates.items():
            key = dict(**base, metric_id=metric)
            rows = run["tables"]["measurements"]
            has_row = any(
                all(row[k] == v for k, v in key.items() if k != "percentage")
                for row in rows
            )
            absent = not has_row and failure is not None
            if absent:
                a = _finding(record, sid)
            else:
                a = _row(checks, key, rows, unit)
            if failure is not None:
                b = failure
            else:
                if checks.noise:
                    production = replay_noise(rgb, regions[0], metric)
                checks.planes(key, production, independent, stages, rectangle)
                checks.compare(key, "replay", a, production.scores[metric], unit=unit)
                b = independent.scores[metric]
            if isinstance(a, float) and a < 0:
                checks.compare(
                    key,
                    "validity",
                    a,
                    "negative_noise" if checks.noise else "negative_sharpness",
                    unit=unit,
                )
            limit = (
                allowance("score", a, b, checks.limits)
                if isinstance(a, float) and isinstance(b, float)
                else None
            )
            checks.compare(key, "score", a, b, unit=unit, limit=limit)
            results.append(
                dict(key=key, production=a, independent=b, absent=absent, unit=unit)
            )
    _changes(checks, run, results, reference)
    return results


def verify_saved(directory: Path, sources: Sources) -> Path:
    """Verify a completed D49 sharpness analysis under D51."""
    return _verify(directory, sources, Checks())


def verify_noise_saved(directory: Path, sources: Sources) -> Path:
    """Verify a completed D60 noise analysis under D63."""
    return _verify(directory, sources, Checks(noise=True))


def _verify(directory: Path, sources: Sources, checks: Checks) -> Path:
    candidates = NOISE_CANDIDATES if checks.noise else CANDIDATES
    directory = directory.resolve()
    run_file = directory / "run.json"
    run_hash = digest(run_file.read_bytes())
    run = read_run(directory)
    if (
        directory.parent.name != "analysis"
        or run["run_id"] != directory.name
        or run["status"] != "complete"
    ):
        raise ValueError("Expected a complete analysis/<run-id> snapshot")
    if (directory.parent.parent / "verification" / directory.name).exists():
        raise FileExistsError("Verification evidence already exists for this run")
    if run["environment"] != sources.environment or datetime.fromisoformat(
        sources.captured_utc
    ) > datetime.fromisoformat(run["started_utc"]):
        raise ValueError("Missing matching pre-run source evidence")
    initial = capture_sources()
    if initial.files != sources.files or initial.environment != sources.environment:
        raise ValueError("Source or environment changed since capture")
    settings, records = prepare_run(
        Path(run["registry_path"]),
        MetricCatalog(NOISE if checks.noise else SHARPNESS),
        {name: {} for name in candidates},
        list(SUPPORT),
        None,
        run["settings"]["registry"]["sha256"],
    )
    if {r.id for r in records} != set(SUPPORT) or any(
        r.role != "pilot"
        or sorted(s.retained_percent for s in r.stacks) != [5, 10, 25, 50, 75, 100]
        for r in records
    ):
        raise ValueError("Expected both pilot recordings with six percentages each")
    expected = json.loads(json.dumps(configuration(settings), default=encode))
    checks.compare({}, "settings", run["settings"], expected)
    results = []
    index = SourceIndex()
    for rec in records:
        saved = next(
            (r for r in run["recordings"] if r["recording"] == asdict(rec.id)), None
        )
        if saved is None:
            checks.compare(
                asdict(rec.id),
                "recording",
                run["settings"]["selected"],
                expected["selected"],
            )
            saved = dict(
                inspection={}, role=None, findings=[], recording=asdict(rec.id)
            )
        results.extend(_record(checks, run, saved, rec, settings.registry, index))
    for table in ("measurements", "comparisons"):
        expected_keys = [o["key"] for o in results if not o["absent"]]
        for row in run["tables"][table]:
            observed = {k: row[k] for k in results[0]["key"]}
            observed["percentage"] = Decimal(str(observed["percentage"]))
            if observed not in expected_keys:
                checks.compare(observed, table + "_unexpected", observed, None)
        checks.compare(
            {},
            table + "_count",
            len(run["tables"][table]),
            sum(not o["absent"] for o in results),
        )
    current = capture_sources()
    if (
        current.files != sources.files
        or current.environment != sources.environment
        or digest(run_file.read_bytes()) != run_hash
    ):
        raise ValueError("Source, environment or saved run changed")
    return publish(directory, run, run_hash, sources, checks, results)
