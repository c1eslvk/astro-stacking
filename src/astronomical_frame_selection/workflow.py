"""Shared sequential workflow for a registry selection. All results are in memory."""

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Event

from .analysis.comparisons import (
    ParetoInputs,
    compare_recording,
    recording_eligibility,
)
from .analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
    Parameters,
    ResolvedSelection,
    iter_measurements,
)
from .analysis.summaries import (
    ObjectSummary,
    RecordingEvidence,
    recording_front,
    summarize_objects,
)
from .domain import (
    AnalysisPurpose,
    Finding,
    Measurement,
    RecordingId,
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

    roi_reason = None
    if not inspection.verified:
        roi_reason = next(
            f.reason
            for f in inspection.findings
            if f.reason.code in ("invalid_roi", "missing_roi", "unverified_roi")
        )
    measurements.extend(
        iter_measurements(
            stack,
            pixels,
            inspection.roi.regions if inspection.roi else (),
            metrics,
            before_metric=before_metric,
            roi_unavailable=roi_reason,
        )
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
    recording: str | RecordingId | None,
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
        try:
            for n, item in enumerate(usable):
                checkpoint(
                    Progress("stack", recording.id, n, len(usable), item.stack.id)
                )
                _measure(item, inspection, metrics, checkpoint, measured, findings)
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
        eligibility = recording_eligibility(
            recording, tuple(findings), values, comparisons, pareto
        )
        results[-1] = replace(
            results[-1],
            comparisons=comparisons,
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
