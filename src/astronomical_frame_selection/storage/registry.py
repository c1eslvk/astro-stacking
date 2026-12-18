"""Read a version-1 experiment registry and inspect registered stack variants."""

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from math import isfinite
from os.path import abspath
from pathlib import Path
from stat import S_ISREG

from ..domain import (
    DatasetRole,
    Reason,
    RecordingId,
    Registry,
    RegistryObject,
    RegistryRecording,
    RegistrySession,
    RegistryStack,
    StackId,
    VariantFinding,
)
from .paths import io_path


class RegistryError(ValueError):
    """Malformed registry input or a selector that cannot resolve its scope."""


class SelectionError(RegistryError):
    """The requested recording does not identify a unique recording."""


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise RegistryError(f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def _decimal_token(token: str) -> Decimal:
    if not isfinite(float(token)):
        raise RegistryError(f"non-finite JSON number {token!r}")
    try:
        return Decimal(token)
    except InvalidOperation as error:
        raise RegistryError(f"unsupported JSON number {token!r}") from error


def _metadata_value(value: object) -> object:
    """Keep the original JSON-native types for opaque metadata and ROI payloads."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, list):
        return [_metadata_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _metadata_value(item) for key, item in value.items()}
    return value


def _metadata_object(value: object, location: str) -> dict:
    return {
        key: _metadata_value(item) for key, item in _object(value, location).items()
    }


def _object(value: object, location: str) -> dict:
    if not isinstance(value, dict):
        raise RegistryError(f"{location}: expected an object")
    return value


def _array(value: object, location: str) -> list:
    if not isinstance(value, list):
        raise RegistryError(f"{location}: expected an array")
    return value


def _check_fields(row: dict, location: str, *allowed: str) -> None:
    unknown = row.keys() - set(allowed)
    if unknown:
        raise RegistryError(f"{location}: unknown fields {sorted(unknown)}")


def _text(value: object, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RegistryError(f"{location}: expected nonblank text")
    return value


def _entries(
    parent: dict,
    collection: str,
    id_key: str,
    location: str,
    *,
    unique_ids: bool = True,
) -> Iterator[tuple[str, dict, str]]:
    seen = set()
    for index, value in enumerate(
        _array(parent.get(collection), f"{location}.{collection}")
    ):
        at = f"{location}.{collection}[{index}]"
        row = _object(value, at)
        name = _text(row.get(id_key), f"{at}.{id_key}")
        if unique_ids and name in seen:
            raise RegistryError(f"{at}.{id_key}: duplicate ID {name!r}")
        seen.add(name)
        yield name, row, at


def _percentage(value: object, location: str) -> int | Decimal:
    if type(value) not in (int, Decimal) or not 0 < value <= 100:
        raise RegistryError(f"{location}: expected a percentage in (0, 100]")
    return value


def _role(value: object, location: str) -> DatasetRole:
    try:
        return DatasetRole(value)
    except ValueError as error:
        raise RegistryError(f"{location}: expected 'pilot' or 'main'") from error


def _expectations(settings: dict) -> dict[DatasetRole, tuple[int | Decimal, ...]]:
    at = "study_settings.expected_percentages"
    config = _object(settings.get("expected_percentages"), at)
    result = {}
    for name, entries in config.items():
        role = _role(name, at)
        values = tuple(
            _percentage(n, f"{at}.{name}[{i}]")
            for i, n in enumerate(_array(entries, f"{at}.{name}"))
        )
        if 100 not in values or len(set(values)) != len(values):
            raise RegistryError(
                f"{at}.{name}: require distinct percentages including 100"
            )
        result[role] = values
    if not result:
        raise RegistryError(f"{at}: configure at least one role")
    return result


def resolve_path(registry_path: Path, source: str) -> Path:
    """Anchor a dataset path to its registry. Absolute native paths are supported."""
    path = Path(_text(source, "source path"))
    if "\x00" in source or (path.anchor and not path.is_absolute()):
        raise RegistryError(f"invalid or partially rooted dataset path {source!r}")
    return registry_path.absolute().parent / path


def _frame_count(value: object, location: str) -> int | None:
    if value is not None and (type(value) is not int or value < 0):
        raise RegistryError(f"{location}: expected a nonnegative integer or null")
    return value


def _stack(
    name: str, row: dict, at: str, recording: RecordingId, path: Path
) -> RegistryStack:
    _check_fields(
        row,
        at,
        "stack_id",
        "retained_percent",
        "path",
        "selected_frame_count",
        "missing_reason",
        "metadata",
    )
    source = _text(row.get("path"), f"{at}.path")
    count = _frame_count(row.get("selected_frame_count"), f"{at}.selected_frame_count")
    reason = row.get("missing_reason")
    if reason is not None:
        _text(reason, f"{at}.missing_reason")
        if count is not None:
            raise RegistryError(f"{at}.missing_reason: selected_frame_count is present")
    return RegistryStack(
        StackId(recording, name),
        _percentage(row.get("retained_percent"), f"{at}.retained_percent"),
        source,
        resolve_path(path, source),
        count,
        reason,
        _metadata_object(row.get("metadata", {}), f"{at}.metadata"),
    )


_FRAME_COUNTS = (
    "original_frame_count",
    "pipp_input_count",
    "pipp_output_count",
    "eligible_frame_pool",
)

_RECORDING_METADATA = (
    "source_mov",
    "capture_time",
    "equipment",
    "optics",
    "iso",
    "exposure_seconds",
    "fps",
    *_FRAME_COUNTS,
    "pipp_output",
    "pipp_version",
    "pipp_settings",
    "autostakkert_version",
    "autostakkert_settings",
    "deviations",
)


def _recording(
    identity: RecordingId,
    row: dict,
    at: str,
    path: Path,
    expected: dict[DatasetRole, tuple[int | Decimal, ...]],
) -> RegistryRecording:
    _check_fields(row, at, "recording_id", "dataset_role", "stacks", "metadata", "roi")
    role = _role(row.get("dataset_role"), f"{at}.dataset_role")
    if role not in expected:
        raise RegistryError(f"{at}.dataset_role: no expected percentages for {role}")
    stacks = tuple(
        _stack(name, entry, location, identity, path)
        for name, entry, location in _entries(
            row, "stacks", "stack_id", at, unique_ids=False
        )
    )
    metadata = dict.fromkeys(_RECORDING_METADATA) | _metadata_object(
        row.get("metadata", {}), f"{at}.metadata"
    )
    for field in _FRAME_COUNTS:
        _frame_count(metadata[field], f"{at}.metadata.{field}")
    for field, reason in _object(
        metadata.get("missing_reasons", {}), f"{at}.metadata.missing_reasons"
    ).items():
        _text(reason, f"{at}.metadata.missing_reasons.{field}")
        if field not in metadata or metadata[field] is not None:
            raise RegistryError(
                f"{at}.metadata.missing_reasons.{field}: expected a null metadata field"
            )
    roi = row.get("roi")
    if roi is not None:
        roi = _metadata_object(roi, f"{at}.roi")
    return RegistryRecording(identity, role, stacks, metadata, roi)


def _parse(root: dict, path: Path) -> Registry:
    version = root.get("format_version")
    if type(version) is not int or version != 1:
        raise RegistryError(f"format_version: expected integer 1, got {version!r}")
    _check_fields(root, "$", "format_version", "study_settings", "objects")
    settings = _object(root.get("study_settings"), "study_settings")
    expected = _expectations(settings)
    objects = []
    for obj, obj_row, obj_at in _entries(root, "objects", "object_id", "$"):
        _check_fields(obj_row, obj_at, "object_id", "sessions", "metadata")
        sessions = []
        for session, session_row, session_at in _entries(
            obj_row, "sessions", "session_id", obj_at
        ):
            _check_fields(
                session_row, session_at, "session_id", "recordings", "metadata"
            )
            recordings = tuple(
                _recording(RecordingId(obj, session, name), row, at, path, expected)
                for name, row, at in _entries(
                    session_row, "recordings", "recording_id", session_at
                )
            )
            sessions.append(
                RegistrySession(
                    session,
                    recordings,
                    _metadata_object(
                        session_row.get("metadata", {}), f"{session_at}.metadata"
                    ),
                )
            )
        objects.append(
            RegistryObject(
                obj,
                tuple(sessions),
                _metadata_object(obj_row.get("metadata", {}), f"{obj_at}.metadata"),
            )
        )
    return Registry(
        path,
        expected,
        tuple(objects),
        {
            k: _metadata_value(v)
            for k, v in settings.items()
            if k != "expected_percentages"
        },
    )


def read_registry(path: Path) -> Registry:
    """Read registry data only. Errors include the input filename."""
    path = Path(path).absolute()
    try:
        content = io_path(path).read_bytes()
        root = json.loads(
            content.decode("utf-8"),
            object_pairs_hook=_unique_fields,
            parse_constant=_decimal_token,
            parse_float=_decimal_token,
        )
        return replace(
            _parse(_object(root, "$"), path), sha256=hashlib.sha256(content).hexdigest()
        )
    except (OSError, ValueError, RecursionError) as error:
        raise RegistryError(f"{path}: {error}") from error


def resolve_scope(
    registry: Registry,
    *,
    recording: str | RecordingId | None = None,
    all_recordings: bool = False,
) -> tuple[RegistryRecording, ...]:
    if all_recordings == (recording is not None):
        raise SelectionError("select either one recording or all recordings")
    records = tuple(
        rec
        for obj in registry.objects
        for session in obj.sessions
        for rec in session.recordings
    )
    if all_recordings:
        return records
    matches = tuple(
        rec for rec in records if recording in (rec.id, rec.id.recording_id)
    )
    if not matches:
        raise SelectionError(f"unknown recording {recording!r}")
    if len(matches) > 1:
        raise SelectionError(
            f"ambiguous recording {recording!r}: {[r.id for r in matches]}"
        )
    return matches


type SourceKey = Path | tuple[int, int]


def inspect_recording(
    registry: Registry,
    recording: RegistryRecording,
    *,
    source_keys: dict[Path, SourceKey] | None = None,
) -> tuple[VariantFinding, ...]:
    """Inspect membership, source identity and file presence without opening images."""
    expected = registry.expected_percentages[recording.role]
    by_percent: dict[int | Decimal, list[RegistryStack]] = defaultdict(list)
    by_id: dict[StackId, list[RegistryStack]] = defaultdict(list)
    by_source: dict[SourceKey, list[RegistryStack]] = defaultdict(list)
    findings = []
    for stack in recording.stacks:
        by_percent[stack.retained_percent].append(stack)
        by_id[stack.id].append(stack)
        try:
            info = io_path(stack.path).stat()
        except (FileNotFoundError, NotADirectoryError):
            info = None
        except OSError as error:
            findings.append(
                VariantFinding(
                    recording.id,
                    stack.retained_percent,
                    Reason(
                        "file_access_error",
                        f"Cannot inspect {stack.source_path!r}: {error}",
                    ),
                    (stack,),
                )
            )
            continue
        source_key = (
            (info.st_dev, info.st_ino)
            if info and info.st_ino
            else Path(abspath(stack.path))
        )
        by_source[source_key].append(stack)
        if info is None or not S_ISREG(info.st_mode):
            findings.append(
                VariantFinding(
                    recording.id,
                    stack.retained_percent,
                    Reason(
                        "missing_file", f"No regular file at {stack.source_path!r}."
                    ),
                    (stack,),
                )
            )
        elif source_keys is not None:
            source_keys[stack.path] = source_key
    for sources in by_source.values():
        if len({s.retained_percent for s in sources}) > 1:
            findings.append(
                VariantFinding(
                    recording.id,
                    None,
                    Reason(
                        "shared_source",
                        "One source is registered at multiple retained percentages.",
                    ),
                    tuple(sources),
                )
            )
    for percent in expected:
        if percent not in by_percent:
            findings.append(
                VariantFinding(
                    recording.id,
                    percent,
                    Reason("missing_variant", f"No stack registered at {percent}%."),
                    (),
                )
            )
    for percent, sources in by_percent.items():
        if percent not in expected:
            findings.append(
                VariantFinding(
                    recording.id,
                    percent,
                    Reason(
                        "unexpected_variant",
                        f"{percent}% is outside this role's configured set.",
                    ),
                    tuple(sources),
                )
            )
        if len(sources) > 1:
            findings.append(
                VariantFinding(
                    recording.id,
                    percent,
                    Reason(
                        "duplicate_variant",
                        f"Multiple stacks registered at {percent}%.",
                    ),
                    tuple(sources),
                )
            )
    for stack_id, sources in by_id.items():
        if len(sources) > 1:
            findings.append(
                VariantFinding(
                    recording.id,
                    None,
                    Reason(
                        "duplicate_stack_id",
                        f"Repeated stack ID {stack_id.stack_id!r}.",
                    ),
                    tuple(sources),
                )
            )
    return tuple(findings)
