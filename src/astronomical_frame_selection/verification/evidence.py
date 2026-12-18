"""Immutable sidecars linked to the saved analysis and the actual checkout bytes."""

import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from ..reporting.tables import encode
from ..runs import provenance
from .checks import Checks


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Sources:
    captured_utc: str
    environment: dict
    files: dict[str, bytes]


def capture_sources() -> Sources:
    """Capture before the authorized analysis in a fresh checkout process."""
    root = Path(__file__).resolve().parents[3]
    paths = [
        root / "uv.lock",
        root / "pyproject.toml",
        *sorted((root / "src" / "astronomical_frame_selection").rglob("*.py")),
    ]
    files = {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}
    env = provenance()
    if not env["commit"] or env["lock_sha256"] != digest(files["uv.lock"]):
        raise ValueError(
            "A versioned checkout and matching dependency lock are required"
        )
    return Sources(datetime.now(UTC).isoformat(), env, files)


def _json(data: object) -> str:
    return json.dumps(
        data, default=encode, allow_nan=False, sort_keys=True, ensure_ascii=False
    )


def publish(
    directory: Path,
    run: dict,
    run_hash: str,
    sources: Sources,
    checks: Checks,
    outcomes: list[dict],
) -> Path:
    """Publish once, with a deterministic source archive even for a dirty tree."""
    target = directory.parent.parent / "verification" / directory.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(target)
    failures = [r for r in checks.rows if r["finding"]]
    missing = sum(
        isinstance(o["production"], str) or isinstance(o["independent"], str)
        for o in outcomes
    )
    status = (
        "withheld" if failures or missing or len(outcomes) != 24 else "checks_passed"
    )
    with TemporaryDirectory(dir=target.parent) as temp:
        staging = Path(temp) / "record"
        staging.mkdir()

        def write(name: str, data: object) -> None:
            (staging / name).write_text(_json(data) + "\n", encoding="utf-8")

        with ZipFile(staging / "sources.zip", "x") as archive:
            for name, content in sorted(sources.files.items()):
                archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
        write(
            "source-manifest.json",
            dict(
                run_id=directory.name,
                captured_utc=sources.captured_utc,
                environment=sources.environment,
                sha256={name: digest(data) for name, data in sources.files.items()},
                archive_sha256=digest((staging / "sources.zip").read_bytes()),
            ),
        )
        fields = [
            "object_id",
            "session_id",
            "recording_id",
            "stack_id",
            "percentage",
            "roi_id",
            "metric_id",
            "stage",
            "coordinate",
            "unit",
            "production",
            "independent",
            "rule",
            "limit",
            "discrepancy",
            "finding",
            "investigation",
        ]
        with (staging / "discrepancies.csv").open(
            "x", newline="", encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(file, fields)
            writer.writeheader()
            for row in failures:
                writer.writerow(
                    {
                        k: _json(v) if isinstance(v, (list, dict, tuple)) else v
                        for k, v in row.items()
                    }
                )
        summary = (
            f"# Numerical verification · {directory.name}\n\n"
            f"Status **{status}**. Recorded {len(outcomes)} of 24 candidate outcomes, "
            f"{missing} unavailable, {len(failures)} discrepancies across {len(checks.rows)} checks.\n\n"
            "Review unavailable inputs and pending discrepancies before acceptance. "
            "Visual assessment and scientific interpretation are separate.\n"
        )
        (staging / "verification-summary.md").write_text(summary, encoding="utf-8")
        write(
            "verification.json",
            dict(
                format_version=1,
                run_id=directory.name,
                run_sha256=run_hash,
                registry_sha256=run["settings"]["registry"]["sha256"],
                metrics=run["settings"]["metrics"],
                created_utc=datetime.now(UTC).isoformat(),
                limits=checks.limits,
                status=status,
                seed=None,
                sidecar_sha256={
                    p.name: digest(p.read_bytes()) for p in staging.iterdir()
                },
                outcomes=outcomes,
                checks=checks.rows,
            ),
        )
        staging.rename(target)
    return target
