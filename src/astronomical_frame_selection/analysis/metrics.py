"""Resolve metric implementations before measuring individual RGB16 stacks."""

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from math import isfinite
from types import MappingProxyType

import numpy as np
from numpy.typing import NDArray

from ..domain import (
    ImageSize,
    Measurement,
    Reason,
    RecordingId,
    Region,
    RegionPurpose,
    RegistryStack,
)

type Parameter = int | float | str | bool
type Parameters = Mapping[str, Parameter]


@dataclass(frozen=True)
class MetricTrace:
    """Short-lived intermediate arrays for independent verification before release."""

    score: float
    stages: dict[str, NDArray[np.float64]]


type TraceCheck = Callable[
    [str, Region, NDArray[np.float64], MetricTrace], Reason | None
]
type MetricFunction = Callable[
    [NDArray[np.float64], Region | None, Parameters], int | float | Reason | MetricTrace
]


class ConfigurationError(ValueError):
    """The selected implementations or their parameters are invalid."""


@dataclass(frozen=True)
class MetricDefinition:
    implementation_id: str
    scientific_outcome: str
    unit: str
    purpose: RegionPurpose | None
    function: MetricFunction
    defaults: Parameters
    validate: Callable[[Parameters], None]
    check_support: Callable[[RecordingId, Sequence[Region]], Reason | None] | None = (
        None
    )
    required_size: ImageSize | None = None


@dataclass(frozen=True)
class ResolvedMetric:
    definition: MetricDefinition
    parameters: Parameters


class ResolvedSelection(tuple[ResolvedMetric, ...]):
    """Immutable execution plan. Construction resolves all entries through a catalog."""

    __slots__ = ()

    def __new__(
        cls, catalog: "MetricCatalog", selections: Mapping[str, Parameters]
    ) -> "ResolvedSelection":
        return super().__new__(cls, catalog._resolve_entries(selections))


class MetricCatalog:
    def __init__(self, definitions: Iterable[MetricDefinition]) -> None:
        self._definitions: dict[str, MetricDefinition] = {}
        for definition in definitions:
            key = definition.implementation_id
            if not all(
                isinstance(s, str) and s.strip()
                for s in (key, definition.scientific_outcome, definition.unit)
            ):
                raise ConfigurationError(
                    "metric ID, scientific outcome and unit must be nonblank"
                )
            if key in self._definitions:
                raise ConfigurationError(f"duplicate metric ID {key!r}")
            if definition.purpose is not None and not isinstance(
                definition.purpose, RegionPurpose
            ):
                raise ConfigurationError(f"{key}: invalid region purpose")
            if not callable(definition.function) or not callable(definition.validate):
                raise ConfigurationError(
                    f"{key}: expected a metric function and a parameter validator"
                )
            if definition.check_support is not None and not callable(
                definition.check_support
            ):
                raise ConfigurationError(f"{key}: expected a support check")
            self._definitions[key] = replace(
                definition, defaults=MappingProxyType(dict(definition.defaults))
            )

    def resolve(self, selections: Mapping[str, Parameters]) -> ResolvedSelection:
        return ResolvedSelection(self, selections)

    def _resolve_entries(
        self, selections: Mapping[str, Parameters]
    ) -> tuple[ResolvedMetric, ...]:
        """Snapshot defaults and overrides and validate every selected metric."""
        if not isinstance(selections, Mapping) or not selections:
            raise ConfigurationError("select at least one metric by ID")
        resolved = []
        for key, overrides in selections.items():
            definition = self._definitions.get(key)
            if definition is None:
                raise ConfigurationError(f"unknown metric ID {key!r}")
            if not isinstance(overrides, Mapping):
                raise ConfigurationError(f"{key}: expected a parameter mapping")
            unknown = overrides.keys() - definition.defaults.keys()
            if unknown:
                raise ConfigurationError(f"{key}: unknown parameters {unknown}")
            parameters = MappingProxyType(dict(definition.defaults) | dict(overrides))
            for name, value in parameters.items():
                if type(value) not in (int, float, str, bool) or (
                    type(value) is float and not isfinite(value)
                ):
                    raise ConfigurationError(
                        f"{key}: invalid scalar parameter {name!r}"
                    )
            try:
                definition.validate(parameters)
            except ValueError as error:
                raise ConfigurationError(f"{key}: {error}") from error
            resolved.append(ResolvedMetric(definition, parameters))
        return tuple(resolved)


def _evaluate(
    metric: ResolvedMetric,
    pixels: NDArray[np.uint16],
    size: ImageSize,
    region: Region | None,
    recording: RecordingId,
    applicable: Sequence[Region],
    check_trace: TraceCheck | None,
) -> int | float | Reason:
    purpose = metric.definition.purpose
    if region is None and purpose is not None:
        return Reason("missing_roi", f"No region for {purpose.value}.")
    try:
        source = pixels if region is None else pixels[region.slices(size)]
    except ValueError as error:
        return Reason("roi_out_of_bounds", str(error))
    required = metric.definition.required_size
    if required is not None and required != size:
        return Reason("incompatible_geometry", f"Expected {required}, got {size}.")
    if metric.definition.check_support is not None:
        if failure := metric.definition.check_support(recording, applicable):
            return failure
    working = source.astype(np.float64)
    working.setflags(write=False)
    value = metric.definition.function(working, region, metric.parameters)
    if isinstance(value, MetricTrace):
        if check_trace is None or region is None:
            return Reason(
                "verification_required",
                "Use the analysis workflow to verify this metric.",
            )
        failure = check_trace(
            metric.definition.implementation_id, region, working, value
        )
        return failure if failure is not None else value.score
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    return value


def measure_stack(
    stack: RegistryStack,
    pixels: NDArray[np.uint16],
    regions: Sequence[Region],
    metrics: ResolvedSelection,
) -> tuple[Measurement, ...]:
    """Run a resolved selection on supplied source pixels and applicable regions."""
    return tuple(iter_measurements(stack, pixels, regions, metrics))


def iter_measurements(
    stack: RegistryStack,
    pixels: NDArray[np.uint16],
    regions: Sequence[Region],
    metrics: ResolvedSelection,
    *,
    before_metric: Callable[[int, str], None] | None = None,
    roi_unavailable: Reason | None = None,
    unavailable_metrics: Mapping[str, Reason] | None = None,
    check_trace: TraceCheck | None = None,
) -> Iterator[Measurement]:
    """Yield finished values and allow the caller to stop before the next metric."""
    if not isinstance(metrics, ResolvedSelection):
        raise ConfigurationError(
            "measure_stack requires a selection from MetricCatalog.resolve"
        )
    if pixels.dtype != np.uint16 or pixels.ndim != 3 or pixels.shape[2] != 3:
        raise ValueError("expected a uint16 array of shape (height, width, 3)")
    size = ImageSize(pixels.shape[1], pixels.shape[0])
    if len({r.region_id for r in regions}) != len(regions):
        raise ValueError("duplicate region ID")
    for index, metric in enumerate(metrics):
        definition = metric.definition
        if before_metric is not None:
            before_metric(index, definition.implementation_id)
        applicable = [r for r in regions if r.purpose == definition.purpose]
        blocked = (unavailable_metrics or {}).get(definition.implementation_id)
        for region in applicable or [None]:
            yield Measurement(
                stack=stack.id,
                retained_percent=stack.retained_percent,
                metric_id=definition.implementation_id,
                unit=definition.unit,
                outcome=(
                    roi_unavailable
                    if roi_unavailable and definition.purpose is not None
                    else blocked
                    or _evaluate(
                        metric,
                        pixels,
                        size,
                        region,
                        stack.id.recording,
                        applicable,
                        check_trace,
                    )
                ),
                roi_id=region.region_id if region else None,
            )
