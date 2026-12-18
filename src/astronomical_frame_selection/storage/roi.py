"""Persist one recording's ROI while preserving all other registry text."""

from dataclasses import asdict, replace

from ..domain import RecordingId, Registry, RoiSelection
from .document import update_registry
from .inspection import inspect_recording_inputs
from .registry import resolve_scope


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
    location = next(
        ["objects", i, "sessions", j, "recordings", k, "roi"]
        for i, obj in enumerate(registry.objects)
        for j, session in enumerate(obj.sessions)
        for k, rec in enumerate(session.recordings)
        if rec.id == identity
    )
    return update_registry(registry, location, payload)
