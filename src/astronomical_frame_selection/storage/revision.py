"""Conservative imports and non-destructive registry revisions."""

import hashlib
import re
from pathlib import Path
from uuid import uuid4

from ..domain import Registry, RegistryRecording
from .document import patch_json
from .project import location
from .registry import read_registry
from .tiff import decode_tiff, inspect_tiff


def parse_log(path: Path) -> dict:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1250")
    text = "\n".join(text.splitlines())
    fields = {}
    if text.startswith("PIPP ("):
        patterns = {
            "pipp_version": r"PIPP version:\s*(v[\d.]+)",
            "pipp_input_count": r"Total input frames:\s*(\d+):?",
            "pipp_output_count": r"Total output frames:\s*(\d+):?",
            "pipp_source": r"Source image files:\s*\n\s*([^\r\n]+)",
        }
    elif text.startswith("<AutoStakkert>"):
        patterns = {
            "autostakkert_version": r"_as_version\s+([\d.]+)",
            "as_input_count": r"Frame count\s+(\d+)",
            "as_source": r"Current file:\s*(.+)",
        }
        settings = [
            int(p)
            for p in re.findall(
                r"(?m)^\s*_stack_frames_percentage_\d+\s+(\d+)\s*$", text
            )
            if 0 < int(p) <= 100
        ]
        if settings:
            fields["as_configured_percentages"] = settings
    else:
        patterns = {
            "as_source": r"[\d:. -]+1/1 file (.+), frames: \d+\(.*",
            "as_input_count": r"[\d:. -]+1/1 file .+, frames: (\d+)\(.*",
        }
    for key, pattern in patterns.items():
        values = {
            v.strip() for v in re.findall(r"(?m)^[ \t]*" + pattern + r"[ \t]*$", text)
        }
        if len(values) > 1:
            raise ValueError(f"Ambiguous {key}. Use a single recording log.")
        if values:
            v = values.pop()
            fields[key] = int(v) if key.endswith("_count") else v
    if not fields:
        raise ValueError("No supported PIPP or AutoStakkert fields.")
    return dict(
        source=str(path.resolve()),
        sha256=hashlib.sha256(raw).hexdigest(),
        fields=fields,
    )


def revision(
    registry: Registry,
    record: RegistryRecording,
    notes: str,
    session: dict,
    metadata: dict,
    changes: dict[int, Path],
) -> Registry:
    path = registry.path
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != registry.sha256:
        raise ValueError("Project changed. Reopen before editing.")
    text = raw.decode("utf8")
    base = location(registry, record.id.object_id, record.id.session_id)
    group = registry.objects[base[1]].sessions[base[3]]
    row = base + [group.recordings.index(record)]
    text = patch_json(text, ["study_settings", "project_notes"], notes)
    text = patch_json(text, base[:-1] + ["metadata"], session)
    text = patch_json(text, row + ["metadata"], metadata)
    if changes:
        text = patch_json(text, row + ["roi"], None)
        seen = set()
        sizes = set()
        for i, stack in enumerate(record.stacks):
            file = changes.get(i, stack.path).resolve()
            header = inspect_tiff(file, fingerprint=True)
            sizes.add(header.size)
            if header.sha256 in seen or len(sizes) > 1:
                raise ValueError("Check duplicates and dimensions before saving.")
            seen.add(header.sha256)
            if i in changes:
                decode_tiff(file, expected_sha256=header.sha256)
                for key, value in dict(
                    path=str(file),
                    metadata={"tiff_sha256": header.sha256},
                    selected_frame_count=None,
                    missing_reason=None,
                ).items():
                    text = patch_json(text, row + ["stacks", i, key], value)
    from tempfile import TemporaryDirectory

    dest = path.with_name(f"{path.stem}-revision-{uuid4().hex[:8]}.json")
    with TemporaryDirectory(dir=path.parent) as tmp:
        candidate = Path(tmp) / dest.name
        candidate.write_text(text, encoding="utf8")
        read_registry(candidate)
        if path.read_bytes() != raw:
            raise ValueError("Project changed during editing.")
        candidate.rename(dest)
    return read_registry(dest)
