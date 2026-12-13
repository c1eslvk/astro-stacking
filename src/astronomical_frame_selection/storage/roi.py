"""Persist one recording's ROI while preserving all other registry text."""

import hashlib
import json
import re
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..domain import RecordingId, Registry, RoiSelection
from .inspection import inspect_recording_inputs
from .paths import io_path
from .registry import read_registry, resolve_scope


def _patch_roi(text: str, path: list[str | int], payload: dict | None) -> str:
    """Walk known valid JSON by key or array index. Avoid rounding decimal tokens."""
    decoder = json.JSONDecoder()
    token = re.compile(r"[^\s,:]")
    start = token.search(text).start()
    for key in path:
        pos = token.search(text, start + 1).start()
        index = 0
        while text[pos] not in "]}":
            field = index
            if text[start] == "{":
                field, pos = decoder.raw_decode(text, pos)
                pos = token.search(text, pos).start()
            if key == field:
                start = pos
                break
            _, end = decoder.raw_decode(text, pos)
            pos = token.search(text, end).start()
            index += 1
        else:
            if key != "roi":
                raise ValueError("Recording no longer present")
            return text[:pos].rstrip() + ', "roi": ' + json.dumps(payload) + text[pos:]
    _, end = decoder.raw_decode(text, start)
    return text[:start] + json.dumps(payload) + text[end:]


def save_roi(
    registry: Registry,
    identity: RecordingId,
    selection: RoiSelection,
    *,
    reviewed: dict[str, str] | None = None,
) -> Registry:
    """Save pending unless the operator confirmed the exact visible stack digests."""
    (recording,) = resolve_scope(registry, recording=identity)
    payload = {
        "basis_stack_id": selection.basis_stack_id,
        "source_width": selection.size.width,
        "source_height": selection.size.height,
        "regions": [asdict(r) for r in selection.regions],
        "verification": {"status": "pending", "reviewed_stack_ids": []},
    }
    check = inspect_recording_inputs(registry, replace(recording, roi=payload))
    basis = [
        h for h in check.headers if h.stack.id.stack_id == selection.basis_stack_id
    ]
    if check.roi is None or len(basis) != 1 or basis[0].header.size != selection.size:
        raise ValueError("Choose a unique available basis and valid, distinct regions.")
    if reviewed is not None:
        current = {h.stack.id.stack_id: h.header.sha256 for h in check.headers}
        if check.review_scope_sha256 is None or current != reviewed:
            raise ValueError(
                "Review every compatible stack. Reload if inputs changed or conflict."
            )
        payload["verification"] = {
            "status": "verified",
            "reviewed_stack_ids": list(current),
            "scope_sha256": check.review_scope_sha256,
        }

    return _publish_roi(registry, identity, payload)


def clear_roi(registry: Registry, identity: RecordingId) -> Registry:
    """Clear the entire selection and its verification in one registry write."""
    resolve_scope(registry, recording=identity)
    return _publish_roi(registry, identity, None)


def _publish_roi(
    registry: Registry, identity: RecordingId, payload: dict | None
) -> Registry:
    path = io_path(registry.path)
    if path.is_symlink():
        raise ValueError("Open the registry directly before saving through a link.")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != registry.sha256:
        raise ValueError("Registry changed on disk. Reopen it before saving.")
    location = next(
        ["objects", i, "sessions", j, "recordings", k, "roi"]
        for i, obj in enumerate(registry.objects)
        for j, session in enumerate(obj.sessions)
        for k, rec in enumerate(session.recordings)
        if rec.id == identity
    )
    updated = _patch_roi(content.decode("utf-8"), location, payload)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_bytes(updated.encode("utf-8"))
        if path.read_bytes() != content:
            raise ValueError("Registry changed during save. Reopen it before saving.")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return read_registry(registry.path)
