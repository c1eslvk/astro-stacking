"""Read the D74 publication and its companion archive without extracting files."""

import csv
import hashlib
import json
from dataclasses import dataclass
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .paths import io_path

PUBLISHED = ("scores.csv", "summary.csv", "curves.png", "curves.pdf")


@dataclass(frozen=True)
class HistoricalStudy:
    manifest: dict
    start: dict
    complete: dict
    tables: dict[str, list[dict]]


def checked(data: bytes, digest: str, name: str) -> bytes:
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Checksum mismatch: {name}")
    return data


def unique(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field in evidence")
    return result


def read_history(path: Path) -> HistoricalStudy:
    """Verify every archived member and the published copies against the manifest."""
    folder = io_path(path.absolute()).parent
    try:
        manifest = json.loads(io_path(path).read_bytes(), object_pairs_hook=unique)
        run = manifest["run"]
        hashes = manifest["sha256"]
        published = manifest["published"]
        if not isinstance(run, str) or not run or set(published) != set(PUBLISHED):
            raise ValueError("Expected the complete D74 publication")
        relative = Path(manifest["archive"].replace("\\", "/"))
        if (
            relative.anchor
            or ".." in relative.parts
            or relative.name != "D74-evidence.zip"
        ):
            raise ValueError("Invalid archive location")
        archive = folder.parent.parent / relative
        if not archive.resolve().is_relative_to(folder.parent.parent.resolve()):
            raise ValueError("Archive outside project")
        blob = checked(archive.read_bytes(), manifest["archive_sha256"], archive.name)
        with ZipFile(BytesIO(blob)) as bundle:
            names = bundle.namelist()
            if set(names) != set(hashes) or len(names) != len(hashes):
                raise ValueError("Archive inventory differs from manifest")
            starts = [name for name in names if name.endswith(f"/{run}/start.json")]
            if len(starts) != 1:
                raise ValueError("Missing or ambiguous source run")
            prefix = starts[0].removesuffix("start.json")
            evidence = {}
            for name in names:
                data = checked(bundle.read(name), hashes[name], name)
                if name in (starts[0], prefix + "complete.json"):
                    evidence[name] = json.loads(data, object_pairs_hook=unique)
        start = evidence[starts[0]]
        complete = evidence[prefix + "complete.json"]
        if start["run_id"] != run or start["config"]["decision"] != "D74":
            raise ValueError("Wrong run ID or study protocol")
        if any(
            complete.get(key) for key in ("unavailable", "findings", "excluded_main")
        ):
            raise ValueError("Unresolved findings in historical completion record")
        for name, digest in complete["sha256"].items():
            if hashes[prefix + name] != digest:
                raise ValueError(f"Completion digest mismatch: {name}")
        tables = {}
        for name in PUBLISHED:
            if published[name] != hashes[prefix + name]:
                raise ValueError(f"Publication differs from archive: {name}")
            data = checked((folder / name).read_bytes(), published[name], name)
            if name.endswith(".csv"):
                rows = list(
                    csv.DictReader(
                        StringIO(data.decode("utf-8"), newline=""), strict=True
                    )
                )
                if not rows or any(
                    row["run_id"] != run or None in row or None in row.values()
                    for row in rows
                ):
                    raise ValueError(f"Invalid rows or run ID: {name}")
                tables[Path(name).stem] = rows
        if len(tables["scores"]) != complete["stack_count"] or any(
            row["status"] != "verified" for row in tables["scores"]
        ):
            raise ValueError("Incomplete or unverified D74 scores")
        return HistoricalStudy(manifest, start, complete, tables)
    except (
        KeyError,
        AttributeError,
        TypeError,
        BadZipFile,
        RuntimeError,
        csv.Error,
        RecursionError,
    ) as error:
        raise ValueError(f"Invalid D74 evidence: {error}") from error
