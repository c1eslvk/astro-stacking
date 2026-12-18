"""Append-only project intake. TIFF files are linked, never moved or rewritten."""

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

from ..domain import (
    DatasetRole,
    RecordingId,
    Registry,
    RegistryRecording,
    RegistryStack,
    StackId,
)
from .document import update_registry
from .inspection import SourceIndex, inspect_recording_inputs
from .paths import io_path
from .registry import read_registry, resolve_scope
from .tiff import TiffHeader

DEFAULT_PERCENTAGES = (5, 10, 25, 50, 75, 100)


def create_project(
    path: Path, percentages: tuple[int, ...] = DEFAULT_PERCENTAGES
) -> Registry:
    if path.suffix.lower() != ".json" or path.name.lower() in {
        "run.json",
        "manifest.json",
    }:
        raise ValueError("Choose a new project JSON filename.")
    if (
        100 not in percentages
        or len(set(percentages)) != len(percentages)
        or any(type(p) is not int or not 0 < p <= 100 for p in percentages)
    ):
        raise ValueError("Use distinct whole percentages from 1 to 100 including 100.")
    settings = {
        "expected_percentages": {role.value: percentages for role in DatasetRole}
    }
    with io_path(path).open("x", encoding="utf-8") as stream:
        json.dump(
            dict(format_version=1, study_settings=settings, objects=[]),
            stream,
            indent=2,
        )
    return read_registry(path)


def add_session(registry: Registry, target: str, session: str) -> Registry:
    entry = dict(session_id=session, recordings=[])
    for i, obj in enumerate(registry.objects):
        if obj.object_id == target:
            return update_registry(
                registry, ["objects", i, "sessions"], append=json.dumps(entry)
            )
    return update_registry(
        registry,
        ["objects"],
        append=json.dumps(dict(object_id=target, sessions=[entry])),
    )


def location(registry: Registry, target: str, session: str) -> list[str | int]:
    for i, obj in enumerate(registry.objects):
        for j, group in enumerate(obj.sessions):
            if (obj.object_id, group.session_id) == (target, session):
                return ["objects", i, "sessions", j, "recordings"]
    raise ValueError("Choose an existing session.")


def add_recording(
    registry: Registry, identity: RecordingId, role: DatasetRole, metadata: dict
) -> Registry:
    entry = dict(
        recording_id=identity.recording_id,
        dataset_role=role.value,
        metadata=metadata,
        stacks=[],
    )
    return update_registry(
        registry,
        location(registry, identity.object_id, identity.session_id),
        append=json.dumps(entry, allow_nan=False),
    )


@dataclass(frozen=True)
class Assignment:
    percentage: int | Decimal
    path: Path
    header: TiffHeader
    frames: int | None = None


def prepare_import(
    registry: Registry, record: RegistryRecording, assignments: list[Assignment]
) -> tuple[list[RegistryStack], list[str]]:
    """Check proposed links and return review warnings before accepting any changes."""
    if not assignments:
        raise ValueError("Choose at least one TIFF.")
    proposed = []
    for item in assignments:
        path = item.path.absolute()
        if not item.header.sha256:
            raise ValueError(f"{path.name} requires a fingerprint.")
        source = (
            path.relative_to(registry.path.parent)
            if path.is_relative_to(registry.path.parent)
            else path
        )
        proposed.append(
            RegistryStack(
                StackId(record.id, f"p{item.percentage}"),
                item.percentage,
                str(source),
                path,
                item.frames,
                None,
                {"tiff_sha256": item.header.sha256},
            )
        )
    index = SourceIndex()
    for other in resolve_scope(registry, all_recordings=True):
        if other.id != record.id:
            inspect_recording_inputs(registry, other, source_index=index)
    candidate = replace(record, stacks=record.stacks + tuple(proposed))
    check = inspect_recording_inputs(registry, candidate, source_index=index)
    warnings = [w.explanation for w in check.warnings]
    for finding in check.findings:
        if finding.reason.code in ("missing_variant", "unverified_roi"):
            warnings.append(finding.reason.explanation)
        elif finding.reason.code != "missing_roi":
            raise ValueError(finding.reason.explanation)
    return proposed, warnings


def import_stacks(
    registry: Registry,
    record: RegistryRecording,
    assignments: list[Assignment],
    *,
    confirm: Callable[[list[str]], bool] | None = None,
) -> Registry:
    stacks, warnings = prepare_import(registry, record, assignments)
    if warnings and (confirm is None or not confirm(warnings)):
        raise ValueError("\n".join(warnings))
    route = location(registry, record.id.object_id, record.id.session_id)
    records = registry.objects[route[1]].sessions[route[3]].recordings
    rows = []
    for stack in stacks:
        fields = dict(
            stack_id=stack.id.stack_id,
            path=stack.source_path,
            metadata=stack.metadata,
            selected_frame_count=stack.selected_frame_count,
        )
        # Keep the exact decimal token from the configured percentages.
        rows.append(
            json.dumps(fields)[:-1]
            + ', "retained_percent": '
            + str(stack.retained_percent)
            + "}"
        )
    return update_registry(
        registry, [*route, records.index(record), "stacks"], append=", ".join(rows)
    )
