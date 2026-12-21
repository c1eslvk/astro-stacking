"""Shared sequential workflow for a registry selection. All results are in memory."""

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Event

from .analysis import lunar
from .analysis.comparisons import (
    ParetoInputs,
    compare_recording,
    recording_eligibility,
)
from .analysis.contrast import WINDOWS
from .analysis.lunar_review import LunarReview, Review
from .analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
    MetricTrace,
    Parameters,
    ResolvedSelection,
    iter_measurements,
)
from .analysis.planetary import NOISE_ID, SHARPNESS_ID
from .analysis.sharpness import Plane
from .analysis.summaries import (
    ObjectSummary,
    RecordingEvidence,
    recording_front,
    summarize_objects,
)
from .domain import (
    AnalysisPurpose,
    DatasetRole,
    Finding,
    Measurement,
    Reason,
    RecordingId,
    Region,
    RegionPurpose,
    Registry,
    RegistryRecording,
    RegistryStack,
    StackId,
    VariantFinding,
)
from .storage.inspection import (
    RecordingInspection,
    SourceIndex,
    StackHeader,
    inspect_recording_inputs,
)
from .storage.registry import RegistryError, read_registry, resolve_scope
from .storage.tiff import StackReadError, decode_tiff
from .verification.planetary import ContrastVerification, Verification, verify_changes


@dataclass(frozen=True)
class Progress:
    stage: str
    recording: RecordingId | None
    completed: int
    total: int
    stack: StackId | None = None
    metric_id: str | None = None


@dataclass(frozen=True)
class RunSettings:
    registry: Registry
    selected: tuple[RecordingId, ...]
    metrics: ResolvedSelection
    pareto: ParetoInputs | None


@dataclass(frozen=True)
class RecordingResult(RecordingEvidence):
    inspection: RecordingInspection
    findings: tuple[Finding | VariantFinding, ...]
    measurements: tuple[Measurement, ...]
    verification: tuple[Verification, ...] = ()
    lunar_reviews: tuple[Review, ...] = ()


@dataclass(frozen=True)
class RunResult:
    settings: RunSettings
    recordings: tuple[RecordingResult, ...]
    stopped_at: Progress | None
    objects: tuple[ObjectSummary, ...] | None = None


class _Cancelled(Exception):
    def __init__(self, checkpoint: Progress):
        self.checkpoint = checkpoint


def _measure(
    item: StackHeader,
    inspection: RecordingInspection,
    metrics: ResolvedSelection,
    checkpoint: Callable[[Progress], None],
    measurements: list[Measurement],
    findings: list[Finding | VariantFinding],
    checks: list[Verification],
    role: DatasetRole,
    review: LunarReview | None,
) -> None:
    stack = item.stack
    try:
        pixels = decode_tiff(stack.path, expected_sha256=item.header.sha256)
    except StackReadError as error:
        findings.append(Finding(stack.id, error.reason))
        return

    def before_metric(index: int, key: str) -> None:
        checkpoint(
            Progress("metric", stack.id.recording, index, len(metrics), stack.id, key)
        )

    def check_trace(
        key: str, region: Region, source: Plane, trace: MetricTrace
    ) -> Reason | None:
        checkpoint(
            Progress(
                "verify",
                stack.id.recording,
                len(checks),
                len(metrics) * len(inspection.headers),
                stack.id,
                key,
            )
        )
        verifier = ContrastVerification if key in WINDOWS else Verification
        check = verifier(stack.id, key, region.region_id)
        checks.append(check)
        try:
            return check.check(pixels, region, source, trace)
        except ArithmeticError as error:
            return check.fail(f"independent calculation failed: {error}")

    roi_reason = None
    if not inspection.verified:
        roi_reason = next(
            f.reason
            for f in inspection.findings
            if f.reason.code in ("invalid_roi", "missing_roi", "unverified_roi")
        )
    regions = inspection.roi.regions if inspection.roi else ()
    if any(m.definition.implementation_id in (SHARPNESS_ID, NOISE_ID) for m in metrics):
        if role != DatasetRole.MAIN:
            roi_reason = Reason(
                "unsupported_role", "The planetary profile excludes pilot recordings."
            )
        elif inspection.verified and _overlapping_patches(regions):
            roi_reason = Reason(
                "overlapping_roi", "Detail and noise regions must be disjoint."
            )
    blocked = {}
    if review is not None:
        if stack.id.recording.object_id.casefold() != "moon":
            roi_reason = Reason(
                "unsupported_target", "The lunar profile requires object ID moon."
            )
        elif _overlapping_patches(regions):
            blocked[lunar.NOISE] = Reason(
                "overlapping_roi", "Choose a noise patch disjoint from detail."
            )
    start = len(measurements)
    measurements.extend(
        iter_measurements(
            stack,
            pixels,
            regions,
            metrics,
            check_trace=check_trace,
            before_metric=before_metric,
            roi_unavailable=roi_reason,
            unavailable_metrics=blocked,
        )
    )
    if review is not None and roi_reason is None:
        review.collect(stack, pixels, regions, measurements[start:])


def _overlapping_patches(regions: Sequence[Region]) -> bool:
    details = [r for r in regions if r.purpose == RegionPurpose.DETAIL]
    noise = [r for r in regions if r.purpose == RegionPurpose.ON_OBJECT_NOISE]
    return any(
        max(a.x, b.x) < min(a.x + a.width, b.x + b.width)
        and max(a.y, b.y) < min(a.y + a.height, b.y + b.height)
        for a in details
        for b in noise
    )


def _select(
    registry: Registry,
    selection: str | RecordingId | Sequence[str | RecordingId] | None,
) -> tuple[RegistryRecording, ...]:
    ordered = resolve_scope(registry, all_recordings=True)
    if selection is None:
        return ordered
    selectors = (selection,) if isinstance(selection, (str, RecordingId)) else selection
    wanted = {resolve_scope(registry, recording=s)[0].id for s in selectors}
    if not wanted:
        raise ConfigurationError("select at least one recording")
    return tuple(r for r in ordered if r.id in wanted)


def _load_registry(path: Path, expected_sha256: str | None) -> Registry:
    registry = read_registry(path)
    if expected_sha256 is not None and registry.sha256 != expected_sha256:
        raise RegistryError("Registry changed on disk. Reopen it before continuing.")
    return registry


def validate(
    path: Path,
    recording: str | RecordingId | Sequence[str | RecordingId] | None,
    cancel: Event,
    progress: Callable[[Progress], None],
    *,
    expected_sha256: str | None = None,
) -> Iterator[tuple[RegistryRecording, RecordingInspection]]:
    """Yield finished inspections only, without decoding images or creating a run."""
    registry = _load_registry(path, expected_sha256)
    records = _select(registry, recording)
    sources = SourceIndex()

    def before_header(stack: RegistryStack, completed: int, total: int) -> None:
        event = Progress(
            "inspect_stack", stack.id.recording, completed, total, stack.id
        )
        progress(event)
        if cancel.is_set():
            raise _Cancelled(event)

    for index, record in enumerate(records):
        progress(Progress("inspect", record.id, index, len(records)))
        if cancel.is_set():
            return
        try:
            inspection = inspect_recording_inputs(
                registry, record, source_index=sources, before_header=before_header
            )
        except _Cancelled:
            return
        yield record, inspection


def analyze(
    path: Path,
    catalog: MetricCatalog,
    selections: Mapping[str, Parameters],
    *,
    recordings: str | RecordingId | Sequence[str | RecordingId] | None = None,
    pareto: ParetoInputs | None = None,
    progress: Callable[[Progress], None] | None = None,
    cancel: Event | None = None,
) -> RunResult:
    """Read settings once. A missing recording selector selects the whole registry."""
    settings, selected = prepare_run(path, catalog, selections, recordings, pareto)
    return execute_run(settings, selected, [], progress, cancel)


def prepare_run(
    path: Path,
    catalog: MetricCatalog,
    selections: Mapping[str, Parameters],
    recordings: str | RecordingId | Sequence[str | RecordingId] | None,
    pareto: ParetoInputs | None,
    expected_sha256: str | None = None,
) -> tuple[RunSettings, tuple[RegistryRecording, ...]]:
    registry = _load_registry(path, expected_sha256)
    selected = _select(registry, recordings)
    metrics = catalog.resolve(selections)
    ids = {m.definition.implementation_id for m in metrics}
    if ids.intersection((lunar.SHARP, lunar.NOISE)) and (
        pareto or ids.intersection((SHARPNESS_ID, NOISE_ID))
    ):
        raise ConfigurationError(
            "Lunar measurements are separate and have no approved Pareto selection."
        )
    if any(m.definition.implementation_id in WINDOWS for m in metrics) and any(
        m.definition.implementation_id in (SHARPNESS_ID, NOISE_ID) for m in metrics
    ):
        raise ConfigurationError("Use separate contrast and planetary profiles.")
    if pareto is not None:
        definitions = {m.definition.implementation_id: m.definition for m in metrics}
        for key, outcome, purpose in (
            (pareto.sharpness, "detail_sharpness", RegionPurpose.DETAIL),
            (pareto.on_object_noise, "on_object_noise", RegionPurpose.ON_OBJECT_NOISE),
        ):
            definition = definitions.get(key)
            if definition is None or (
                definition.scientific_outcome,
                definition.purpose,
            ) != (outcome, purpose):
                raise ConfigurationError(
                    f"Pareto {outcome} requires a selected {outcome} metric on {purpose.value} regions, got {key!r}"
                )
    settings = RunSettings(registry, tuple(r.id for r in selected), metrics, pareto)
    return settings, selected


def execute_run(
    settings: RunSettings,
    selected: tuple[RegistryRecording, ...],
    results: list[RecordingResult],
    progress: Callable[[Progress], None] | None,
    cancel: Event | None,
) -> RunResult:
    """Keep finished work in results even when a caller must handle a fatal error."""
    registry, metrics, pareto = settings.registry, settings.metrics, settings.pareto

    def checkpoint(event: Progress) -> None:
        if progress is not None:
            progress(event)
        if cancel is not None and cancel.is_set():
            raise _Cancelled(event)

    def before_header(stack: RegistryStack, completed: int, total: int) -> None:
        checkpoint(
            Progress("inspect_stack", stack.id.recording, completed, total, stack.id)
        )

    sources = SourceIndex()
    for index, recording in enumerate(selected):
        try:
            checkpoint(Progress("inspect", recording.id, index, len(selected)))
            inspection = inspect_recording_inputs(
                registry,
                recording,
                source_index=sources,
                before_header=before_header,
            )
        except _Cancelled as stop:
            return RunResult(settings, tuple(results), stop.checkpoint)
        findings = list(inspection.findings)
        ambiguous = {
            s.id
            for f in findings
            if isinstance(f, VariantFinding)
            and f.reason.code
            in ("duplicate_variant", "duplicate_stack_id", "shared_source")
            for s in f.sources
        }
        usable = [h for h in inspection.headers if h.stack.id not in ambiguous]
        measured: list[Measurement] = []
        checks: list[Verification] = []
        review = (
            LunarReview()
            if any(
                m.definition.implementation_id in (lunar.SHARP, lunar.NOISE)
                for m in metrics
            )
            else None
        )
        try:
            for n, item in enumerate(usable):
                checkpoint(
                    Progress("stack", recording.id, n, len(usable), item.stack.id)
                )
                _measure(
                    item,
                    inspection,
                    metrics,
                    checkpoint,
                    measured,
                    findings,
                    checks,
                    recording.role,
                    review,
                )
            checkpoint(Progress("compare", recording.id, index, len(selected)))
        except _Cancelled as stop:
            interrupted = stop.checkpoint
        else:
            interrupted = None
        finally:
            # Preserve finished measurements if comparison or a metric raises.
            values = tuple(measured)
            results.append(
                RecordingResult(
                    inspection,
                    tuple(findings),
                    values,
                    verification=tuple(checks),
                    recording=recording.id,
                    role=recording.role,
                    comparisons=(),
                    eligibility=(),
                    membership=(),
                )
            )
        if interrupted is not None:
            return RunResult(settings, tuple(results), interrupted)
        comparisons = compare_recording(recording, values, inspection.verified)
        if checks:
            comparisons = verify_changes(comparisons, checks)
        eligibility = recording_eligibility(
            recording, tuple(findings), values, comparisons, pareto
        )
        results[-1] = replace(
            results[-1],
            comparisons=comparisons,
            lunar_reviews=review.finish(
                {
                    (c.tested.stack, c.tested.metric_id): c.difference
                    for c in comparisons
                }
            )
            if review
            else (),
            eligibility=eligibility,
            membership=recording_front(
                recording.id,
                comparisons,
                pareto,
                registry.expected_percentages[recording.role],
            )
            if pareto
            and any(
                e.purpose == AnalysisPurpose.FULL_PARETO_FRONT and e.eligible
                for e in eligibility
            )
            else (),
        )
    try:
        checkpoint(Progress("aggregate", None, len(results), len(selected)))
    except _Cancelled as stop:
        return RunResult(settings, tuple(results), stop.checkpoint)
    objects = summarize_objects(results, registry.expected_percentages, metrics)
    return RunResult(settings, tuple(results), None, objects)
