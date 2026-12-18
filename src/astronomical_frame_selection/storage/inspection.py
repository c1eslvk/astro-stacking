"""Recording-level TIFF geometry and stored manual ROI review inspection."""

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from decimal import Decimal

from ..domain import (
    Finding,
    ImageSize,
    Reason,
    Region,
    RegionPurpose,
    Registry,
    RegistryRecording,
    RegistryStack,
    RoiSelection,
    VariantFinding,
)
from .registry import SourceKey, inspect_recording
from .tiff import StackReadError, TiffHeader, inspect_tiff


@dataclass(frozen=True)
class StackHeader:
    stack: RegistryStack
    header: TiffHeader


@dataclass(frozen=True)
class RecordingInspection:
    headers: tuple[StackHeader, ...]
    findings: tuple[Finding | VariantFinding, ...]
    roi: RoiSelection | None
    review_scope_sha256: str | None
    verified: bool
    warnings: tuple[Reason, ...] = ()


def _label(stack: RegistryStack) -> str:
    rec = stack.id.recording
    return (
        f"{rec.object_id}/{rec.session_id}/{rec.recording_id}/{stack.id.stack_id} "
        f"({stack.retained_percent}%, {stack.source_path!r})"
    )


class SourceIndex:
    """Track first occurrences in one selection without reading TIFFs twice."""

    def __init__(self) -> None:
        self.files: dict[SourceKey, RegistryStack] = {}
        self.contents: dict[str, tuple[SourceKey, RegistryStack]] = {}

    def check_file(self, stack: RegistryStack, key: SourceKey) -> Reason | None:
        first = self.files.setdefault(key, stack)
        if first.id.recording != stack.id.recording:
            return Reason(
                "shared_recording_source",
                f"Same file in different recordings: {_label(first)} and {_label(stack)}. Check the assignments.",
            )
        return None

    def check_content(
        self, stack: RegistryStack, key: SourceKey, digest: str
    ) -> Reason | None:
        first_key, first = self.contents.setdefault(digest, (key, stack))
        if first_key != key:
            return Reason(
                "duplicate_content",
                f"Different files have identical TIFF bytes: {_label(first)} and {_label(stack)}. Review the inputs.",
            )
        return None


def _digest_failure(stack: RegistryStack, actual: str | None) -> Reason | None:
    expected = stack.metadata.get("tiff_sha256")
    if expected is None:
        return None
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
        return Reason(
            "invalid_tiff_sha256",
            f"{_label(stack)}: tiff_sha256 must contain 64 hexadecimal digits. Check the registry.",
        )
    if expected.lower() != actual:
        return Reason(
            "tiff_sha256_mismatch",
            f"{_label(stack)}: expected SHA-256 {expected}, found {actual}. Check the original file and registry before measuring.",
        )
    return None


def _selection(data: dict) -> RoiSelection:
    basis = data.get("basis_stack_id")
    if not isinstance(basis, str) or not basis.strip():
        raise ValueError("ROI needs a basis_stack_id")
    size = ImageSize(data.get("source_width"), data.get("source_height"))
    rows = data.get("regions")
    if not isinstance(rows, list) or not rows:
        raise ValueError("ROI needs a nonempty regions array")
    regions = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each ROI region must be an object")
        region = Region(
            row.get("region_id"),
            RegionPurpose(row.get("purpose")),
            row.get("x"),
            row.get("y"),
            row.get("width"),
            row.get("height"),
        )
        if region.region_id in seen:
            raise ValueError(f"duplicate ROI region ID {region.region_id!r}")
        region.slices(size)
        regions.append(region)
        seen.add(region.region_id)
    return RoiSelection(basis, size, tuple(regions))


def _scope_digest(
    rec: RegistryRecording, roi: RoiSelection, headers: list[StackHeader]
) -> str:
    """Bind the saved review to its recording, rectangles, stack mapping and file bytes."""
    digests = {item.stack.id: item.header.sha256 for item in headers}

    def percentage_key(stack: RegistryStack) -> tuple[str, int]:
        # Equivalent JSON spellings (25, 25.0, 2.5e1) identify one variant.
        parts = Decimal(stack.retained_percent).as_tuple()
        digits = "".join(map(str, parts.digits))
        significant = digits.rstrip("0")
        return significant, int(parts.exponent) + len(digits) - len(significant)

    scope = {
        "recording": asdict(rec.id),
        "basis": roi.basis_stack_id,
        "size": asdict(roi.size),
        "regions": [asdict(r) for r in sorted(roi.regions, key=lambda r: r.region_id)],
        "stacks": [
            (s.id.stack_id, percentage_key(s), s.source_path, digests.get(s.id))
            for s in sorted(rec.stacks, key=lambda s: s.id.stack_id)
        ],
    }
    return hashlib.sha256(
        json.dumps(scope, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _review_matches(data: object, digest: str, headers: list[StackHeader]) -> bool:
    if not isinstance(data, dict) or data.get("status") != "verified":
        return False
    ids = data.get("reviewed_stack_ids")
    return (
        isinstance(ids, list)
        and all(isinstance(s, str) for s in ids)
        and sorted(ids) == sorted(h.stack.id.stack_id for h in headers)
        and data.get("scope_sha256") == digest
    )


def inspect_recording_inputs(
    registry: Registry,
    recording: RegistryRecording,
    *,
    fingerprint_inputs: bool = False,
    source_index: SourceIndex | None = None,
    before_header: Callable[[RegistryStack, int, int], None] | None = None,
) -> RecordingInspection:
    """Inspect one registered recording without decoding or retaining pixel arrays."""
    index = source_index if source_index is not None else SourceIndex()
    source_keys = {}
    variants = inspect_recording(registry, recording, source_keys=source_keys)
    warnings = []
    findings: list[Finding | VariantFinding] = list(variants)
    skipped = {
        s.path
        for f in variants
        if f.reason.code in ("missing_file", "file_access_error")
        for s in f.sources
    }
    roi = None
    if recording.roi is None:
        findings.append(
            Finding(recording.id, Reason("missing_roi", "No ROI selection is saved."))
        )
    else:
        try:
            roi = _selection(recording.roi)
        except ValueError as error:
            findings.append(Finding(recording.id, Reason("invalid_roi", str(error))))

    headers = []
    candidates = [s for s in recording.stacks if s.path not in skipped]
    for position, stack in enumerate(candidates):
        if before_header is not None:
            before_header(stack, position, len(candidates))
        key = source_keys[stack.path]
        if warning := index.check_file(stack, key):
            warnings.append(warning)
        try:
            header = inspect_tiff(
                stack.path,
                fingerprint=(
                    fingerprint_inputs
                    or roi is not None
                    or source_index is not None
                    or stack.metadata.get("tiff_sha256") is not None
                ),
            )
            if header.sha256 is not None:
                if warning := index.check_content(stack, key, header.sha256):
                    warnings.append(warning)
            if failure := _digest_failure(stack, header.sha256):
                findings.append(Finding(stack.id, failure))
                continue
            headers.append(StackHeader(stack, header))
        except StackReadError as error:
            findings.append(Finding(stack.id, error.reason))

    reference = next((h for h in headers if h.stack.retained_percent == 100), None)
    basis = next(
        (h for h in headers if roi and h.stack.id.stack_id == roi.basis_stack_id), None
    )
    anchor = basis or reference or next(iter(headers), None)
    compatible = bool(headers)
    if anchor:
        for item in headers:
            if item.header.size != anchor.header.size:
                compatible = False
                findings.append(
                    Finding(
                        item.stack.id,
                        Reason(
                            "incompatible_geometry",
                            f"{item.header.size} differs from {anchor.stack.id.stack_id!r} ({anchor.header.size}).",
                        ),
                    )
                )
            if roi:
                for region in roi.regions:
                    try:
                        region.slices(item.header.size)
                    except ValueError as error:
                        findings.append(
                            Finding(
                                item.stack.id, Reason("roi_out_of_bounds", str(error))
                            )
                        )
        if roi and roi.size != anchor.header.size:
            compatible = False
            findings.append(
                Finding(
                    recording.id,
                    Reason(
                        "roi_size_mismatch",
                        "Saved source dimensions differ from the current stack geometry.",
                    ),
                )
            )
    digest = None
    verified = False
    if roi:
        if not basis:
            findings.append(
                Finding(
                    recording.id,
                    Reason(
                        "roi_basis_unavailable",
                        f"Saved basis {roi.basis_stack_id!r} is unavailable.",
                    ),
                )
            )
        ambiguous = any(
            f.reason.code
            in ("duplicate_stack_id", "duplicate_variant", "shared_source")
            for f in variants
        )
        if compatible and not ambiguous and basis is not None:
            digest = _scope_digest(recording, roi, headers)
            verified = _review_matches(
                recording.roi.get("verification"), digest, headers
            )
        if not verified:
            findings.append(
                Finding(
                    recording.id,
                    Reason(
                        "unverified_roi",
                        "A manual review matching the saved ROI and current stacks is required.",
                    ),
                )
            )
    return RecordingInspection(
        tuple(headers), tuple(findings), roi, digest, verified, tuple(warnings)
    )
