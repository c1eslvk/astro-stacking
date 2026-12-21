"""Persist a shared workflow invocation and reopen its self-contained evidence."""

import hashlib
import json
import logging
import math
import platform
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from threading import Event
from time import perf_counter
from typing import Iterator
from uuid import uuid4

from .analysis import lunar
from .analysis.comparisons import ParetoInputs
from .analysis.contrast import CONTRAST, WINDOWS
from .analysis.metrics import MetricCatalog, Parameters
from .analysis.planetary import PARETO, PLANETARY
from .domain import AnalysisPurpose, RecordingId
from .reporting import figures
from .reporting.tables import COLUMNS, Tables, build_tables, encode, write_csv
from .storage.paths import io_path
from .verification.planetary import CONTRAST_LIMITS, LIMITS, LUNAR_LIMITS
from .workflow import (
    Progress,
    RecordingResult,
    RunResult,
    RunSettings,
    execute_run,
    prepare_run,
)


def provenance() -> dict:
    root = Path(__file__).resolve().parents[2]
    lock = root / "uv.lock"
    data = dict(
        python=platform.python_version(),
        os=platform.platform(),
        architecture=platform.machine(),
        versions={
            name: version(name)
            for name in (
                "astronomical-frame-selection",
                "numpy",
                "tifffile",
                "matplotlib",
            )
        },
        commit=None,
        dirty=None,
        lock_sha256=None,
    )
    if not (root / "src" / "astronomical_frame_selection" / "runs.py").is_file():
        return data
    try:
        if lock.is_file():
            data["lock_sha256"] = hashlib.sha256(lock.read_bytes()).hexdigest()
        if (root / ".git").exists():

            def git(*args: str) -> str:
                return subprocess.check_output(
                    ["git", *args],
                    cwd=root,
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                ).strip()

            data["commit"] = git("rev-parse", "HEAD")
            data["dirty"] = bool(git("status", "--porcelain"))
    except (OSError, subprocess.SubprocessError):
        pass
    return data


@contextmanager
def publish(path: Path) -> Iterator[Path]:
    temporary = path.with_suffix(path.suffix + ".part")
    try:
        yield temporary
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _valid_value(value: object) -> bool:
    if isinstance(value, dict):
        return (
            type(value.get("numerator")) is int
            and type(value.get("denominator")) is int
            and value["denominator"] > 0
        )
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _validate_tables(tables: dict, run_id: str) -> None:
    if tables.keys() != COLUMNS.keys():
        raise ValueError("Missing or unknown run tables")
    for name, rows in tables.items():
        fields = set(COLUMNS[name].split())
        if not isinstance(rows, list):
            raise ValueError(f"Invalid table: {name}")
        for row in rows:
            if (
                not isinstance(row, dict)
                or not fields <= row.keys()
                or row["run_id"] != run_id
            ):
                raise ValueError(f"Invalid row in {name}")
            if "value" in fields:
                if row["status"] == "unavailable":
                    if row["value"] is not None or not row["reason"]:
                        raise ValueError(f"Invalid omission in {name}")
                elif row["status"] != "available" or not _valid_value(row["value"]):
                    raise ValueError(f"Invalid outcome in {name}")


def _validate_snapshot(data: dict) -> None:
    settings = data.get("settings")
    if not isinstance(settings, dict):
        raise ValueError("Missing analysis settings")
    registry = settings.get("registry")
    metrics = settings.get("metrics")
    selected = settings.get("selected")
    if (
        not isinstance(registry, dict)
        or not isinstance(registry.get("sha256"), str)
        or len(registry["sha256"]) != 64
        or not set(registry["sha256"]) <= set("0123456789abcdef")
        or not isinstance(registry.get("objects"), list)
        or not isinstance(registry.get("expected_percentages"), dict)
        or not isinstance(selected, list)
        or any(
            not isinstance(item, dict)
            or not {"object_id", "session_id", "recording_id"} <= item.keys()
            for item in selected
        )
        or not isinstance(metrics, list)
        or not metrics
        or any(
            not isinstance(m, dict)
            or not m.get("implementation_id")
            or not m.get("unit")
            or not m.get("scientific_outcome")
            or not isinstance(m.get("parameters"), dict)
            for m in metrics
        )
    ):
        raise ValueError("Invalid registry or metric snapshot")
    records = data["recordings"]
    if any(
        not isinstance(r, dict) or not isinstance(r.get("inspection"), dict)
        for r in records
    ):
        raise ValueError("Invalid recording evidence")
    if [r.get("recording") for r in records] != selected[: len(records)]:
        raise ValueError("Recording selection mismatch")
    tables = data["tables"]
    if len(tables["eligibility"]) != len(AnalysisPurpose) * sum(
        r.get("compared") is True for r in records
    ):
        raise ValueError("Missing or extra recording decisions")
    if data["batch_summarized"] and len(tables["measurements"]) != len(
        tables["comparisons"]
    ):
        raise ValueError("Measurement and comparison counts differ")
    if data["batch_summarized"] and (
        len(records) != len(selected)
        or any(r.get("compared") is not True for r in records)
    ):
        raise ValueError("Incomplete recording selection")
    if not data["batch_summarized"] and (
        data["tables"]["sessions"] or data["tables"]["objects"]
    ):
        raise ValueError("Unexpected partial batch summaries")


def read_run(directory: Path) -> dict:
    """Check the format-1 snapshot without requiring the original inputs or exports."""
    data = json.loads((io_path(directory) / "run.json").read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or type(data.get("format_version")) is not int
        or data["format_version"] != 1
    ):
        raise ValueError("Unsupported run format")
    status = data.get("status")
    environment = data.get("environment")
    artifacts = data.get("artifacts")
    run_id = data.get("run_id")
    tables = data.get("tables")
    if (
        status not in ("complete", "cancelled", "failed")
        or not {"registry_path", "started_utc", "elapsed_seconds", "stopped_at"}
        <= data.keys()
        or not isinstance(run_id, str)
        or not run_id.strip()
        or not isinstance(data.get("recordings"), list)
        or not isinstance(tables, dict)
        or not isinstance(artifacts, list)
        or not all(isinstance(a, str) and a for a in artifacts)
        or len(set(artifacts)) != len(artifacts)
    ):
        raise ValueError("Invalid run record")
    if tables or status != "failed":
        _validate_tables(tables, run_id)
    # Early failures can precede configuration, measurement or log creation.
    if status == "failed":
        return data
    if (
        not isinstance(environment, dict)
        or not environment.get("python")
        or not environment.get("os")
        or not environment.get("architecture")
        or not isinstance(environment.get("versions"), dict)
        or not environment["versions"].get("astronomical-frame-selection")
        or type(data.get("batch_summarized")) is not bool
        or "run.log" not in artifacts
    ):
        raise ValueError("Missing provenance or termination information")
    _validate_snapshot(data)
    if status == "complete":
        required = {f"{name}.csv" for name in COLUMNS}
        if (
            not data["batch_summarized"]
            or data.get("stopped_at") is not None
            or not required.issubset(artifacts)
        ):
            raise ValueError("Incomplete run marked complete")
    elif (
        not isinstance(data.get("stopped_at"), dict)
        or not data["stopped_at"].get("stage")
        or data["batch_summarized"] != (data["stopped_at"]["stage"] == "export")
    ):
        raise ValueError("Missing cancellation checkpoint")
    return data


def configuration(settings: RunSettings) -> dict:
    metrics = []
    for metric in settings.metrics:
        definition = metric.definition
        metrics.append(
            dict(
                implementation_id=definition.implementation_id,
                scientific_outcome=definition.scientific_outcome,
                unit=definition.unit,
                purpose=definition.purpose,
                parameters=dict(metric.parameters),
            )
        )
    result = dict(
        registry=settings.registry,
        selected=settings.selected,
        metrics=metrics,
        pareto=settings.pareto,
    )
    if any(
        m["implementation_id"] in (PARETO.sharpness, PARETO.on_object_noise)
        for m in metrics
    ):
        result["verification"] = dict(
            method="planetary.scalar.v1", limits=LIMITS, change_ulp_per_subtraction=1
        )
    if any(m["implementation_id"] in (lunar.SHARP, lunar.NOISE) for m in metrics):
        result["verification"] = dict(
            method="moon.scalar.v1", limits=LUNAR_LIMITS, change_ulp_per_subtraction=1
        )
        result["lunar_review"] = dict(
            search_radius_px=4, placement_px=1, nested_noise_px=8, recommendations=False
        )
    elif any(m["implementation_id"] in WINDOWS for m in metrics):
        result["verification"] = dict(
            method="contrast.integer.v1",
            limits=CONTRAST_LIMITS,
            change_ulp_per_subtraction=1,
        )
    return result


def export(
    directory: Path,
    tables: Tables,
    artifacts: list[str],
    checkpoint: Callable[[Progress], None],
    export_sha256: dict[str, str],
) -> None:
    @contextmanager
    def publish_export(filename: str) -> Iterator[Path]:
        with publish(directory / filename) as temp:
            yield temp
            with temp.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
        artifacts.append(filename)
        export_sha256[filename] = digest

    pages = list(figures.pages(tables))
    total = len(tables) + 2 * len(pages)
    completed = 0
    for name, rows in tables.items():
        checkpoint(Progress("export", None, completed, total))
        filename = name + ".csv"
        with publish_export(filename) as temp:
            write_csv(temp, name, rows)
        completed += 1
    for index, (title, panels) in enumerate(pages, 1):
        checkpoint(Progress("export", None, completed, total))
        figure = figures.render(title, panels, directory.name)
        for extension in ("png", "pdf"):
            if extension == "pdf":
                checkpoint(Progress("export", None, completed, total))
            filename = f"figure-{index:04}.{extension}"
            with publish_export(filename) as temp:
                figure.savefig(temp, format=extension, dpi=150)
            completed += 1
        figure.clear()
    checkpoint(Progress("export", None, completed, total))


class _RunLog(logging.FileHandler):
    """Retain the first I/O error even when logging suppresses exceptions."""

    failure: Exception | None = None

    def handleError(self, record: logging.LogRecord) -> None:
        if self.failure is None:
            self.failure = sys.exception()

    def check(self) -> None:
        if self.failure is not None:
            raise self.failure


class _StopExport(Exception):
    pass


def analyze_and_save(
    path: Path,
    catalog: MetricCatalog,
    selections: Mapping[str, Parameters],
    *,
    output_root: Path = Path("results"),
    recordings: str | RecordingId | Sequence[str | RecordingId] | None = None,
    pareto: ParetoInputs | None = None,
    progress: Callable[[Progress], None] | None = None,
    cancel: Event | None = None,
    stochastic: Mapping[str, object] | None = None,
    expected_sha256: str | None = None,
) -> Path:
    """Return a completed or cancelled directory. Fatal errors propagate after finalization."""
    start = perf_counter()
    now = datetime.now(UTC)
    environment = provenance()
    public_directory = Path(output_root).absolute() / (
        now.strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex
    )
    directory = io_path(public_directory)
    directory.mkdir(parents=True)
    artifacts = []
    data = dict(
        format_version=1,
        environment=environment,
        run_id=directory.name,
        started_utc=now.isoformat(),
        registry_path=str(Path(path).absolute()),
        status="failed",
        artifacts=artifacts,
        export_sha256={},
        settings=None,
        tables={},
        recordings=[],
        stopped_at=None,
        stochastic=None,
    )
    logger = logging.Logger(directory.name)
    results: list[RecordingResult] = []
    settings = None
    current = None

    def report(event: Progress) -> None:
        nonlocal current
        current = event
        if progress:
            progress(event)
        if event.stage == "export" and cancel is not None and cancel.is_set():
            raise _StopExport

    def capture(run: RunResult) -> None:
        data["tables"] = build_tables(directory.name, run)
        data["batch_summarized"] = run.objects is not None
        for record in run.recordings:
            data["recordings"].append(
                dict(
                    recording=record.recording,
                    role=record.role,
                    inspection=record.inspection,
                    findings=record.findings,
                    verification=record.verification,
                    **(
                        {"lunar_reviews": record.lunar_reviews}
                        if record.lunar_reviews
                        else {}
                    ),
                    compared=bool(record.eligibility),
                )
            )
            for check in record.verification:
                if check.failure:
                    logger.error("verification %s %s", check.stack, check.failure)
            for warning in record.inspection.warnings:
                logger.warning("inspect %s %s", record.recording, warning)
            for finding in record.findings:
                logger.warning("inspect %s %s", record.recording, finding)
            for measurement in record.measurements:
                if not measurement.available:
                    logger.warning(
                        "measure %s %s %s",
                        measurement.stack,
                        measurement.metric_id,
                        measurement.outcome,
                    )
            for decision in record.eligibility:
                if not decision.eligible:
                    logger.warning(
                        "exclude %s %s %s",
                        record.recording,
                        decision.purpose,
                        decision.exclusions,
                    )

    log_path = directory / "run.log.part"
    pending = None
    handler = None
    try:
        handler = _RunLog(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.info("start %s registry=%s", directory.name, path)
        try:
            handler.check()
            if stochastic is not None:
                data["stochastic"] = json.loads(
                    json.dumps(dict(stochastic), allow_nan=False)
                )
            settings, selected = prepare_run(
                path, catalog, selections, recordings, pareto, expected_sha256
            )
            data["settings"] = configuration(settings)
            run = execute_run(settings, selected, results, report, cancel)
            capture(run)
            handler.check()
            if run.stopped_at is None:
                export(
                    directory, data["tables"], artifacts, report, data["export_sha256"]
                )
                data["status"] = "complete"
            else:
                data.update(status="cancelled", stopped_at=run.stopped_at)
        except _StopExport:
            data.update(status="cancelled", stopped_at=current)
        except Exception as error:
            logger.exception("fatal %s", current)
            data.update(error=str(error), stopped_at=current)
            if settings and not data["tables"]:
                capture(RunResult(settings, tuple(results), current))
            error.add_note(f"Run directory: {directory}")
            raise
        finally:
            data["diagnostics"] = {
                "findings": sum(len(record.findings) for record in results),
                "warnings": sum(len(record.inspection.warnings) for record in results),
                "unavailable_measurements": sum(
                    not m.available for record in results for m in record.measurements
                ),
                "excluded_purposes": sum(
                    not e.eligible for record in results for e in record.eligibility
                ),
            }
            if (data.get("settings") or {}).get("verification"):
                checks = [check for r in results for check in r.verification]
                data["diagnostics"].update(
                    verified_scores=sum(
                        c.independent is not None
                        and c.metric_id in c.stages
                        and c.stages[c.metric_id].max_fraction_of_limit <= 1
                        for c in checks
                    ),
                    verified_changes=sum(
                        "change" in c.stages and not c.failure for c in checks
                    ),
                    verification_failures=sum(c.failure is not None for c in checks),
                )
            logger.info("summary %s", data["diagnostics"])
            logger.info(
                "finish %s status=%s checkpoint=%s",
                directory.name,
                data["status"],
                data["stopped_at"],
            )
    except Exception as error:
        pending = error
        data.update(status="failed", error=str(error), stopped_at=current)
        raise
    finally:
        try:
            if handler is not None:
                handler.close()
                handler.check()
                log_path.replace(directory / "run.log")
                artifacts.append("run.log")
        except Exception as error:
            data.update(status="failed", log_error=str(error), stopped_at=current)
            data.setdefault("error", str(error))
            log_path.unlink(missing_ok=True)
            if pending is None:
                error.add_note(f"Run directory: {directory}")
                raise
            if pending is not error:
                pending.add_note(f"Log publication failed: {error}")
        finally:
            data["elapsed_seconds"] = perf_counter() - start
            with publish(directory / "run.json") as temp:
                temp.write_text(
                    json.dumps(data, default=encode, allow_nan=False, indent=2),
                    encoding="utf-8",
                )
    return public_directory


def run_profile(
    path: Path,
    recording: str | RecordingId | tuple[RecordingId, ...] | None,
    output_root: Path,
    progress: Callable[[Progress], None],
    cancel: Event,
    *,
    expected_sha256: str | None = None,
    profile: str = "diagnostic",
) -> Path:
    """Resolve the same explicit analysis profile for both interfaces."""
    from .analysis.diagnostics import DIAGNOSTICS

    if profile == "planetary":
        definitions, pareto = PLANETARY, PARETO
    elif profile == "lunar":
        definitions, pareto = lunar.LUNAR, None
    elif profile == "contrast":
        definitions, pareto = CONTRAST, None
    elif profile == "diagnostic":
        definitions, pareto = DIAGNOSTICS, None
    else:
        raise ValueError(f"Unknown profile: {profile}")

    return analyze_and_save(
        path,
        MetricCatalog(definitions),
        {metric.implementation_id: {} for metric in definitions},
        pareto=pareto,
        recordings=recording,
        output_root=output_root,
        progress=progress,
        cancel=cancel,
        expected_sha256=expected_sha256,
    )


def run_diagnostics(
    path: Path,
    recording: str | RecordingId | None,
    output_root: Path,
    progress: Callable[[Progress], None],
    cancel: Event,
    *,
    expected_sha256: str | None = None,
) -> Path:
    """Keep the original diagnostic-only Python entry point."""
    return run_profile(
        path, recording, output_root, progress, cancel, expected_sha256=expected_sha256
    )
