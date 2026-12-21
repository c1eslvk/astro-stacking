"""In-memory records shared by stack measurement and comparative analysis."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from math import isfinite
from pathlib import Path


def _require_text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonblank string")


@dataclass(frozen=True)
class RecordingId:
    """Identify a recording within its object and observing session."""

    object_id: str
    session_id: str
    recording_id: str

    def __post_init__(self) -> None:
        _require_text(self.object_id, "object_id")
        _require_text(self.session_id, "session_id")
        _require_text(self.recording_id, "recording_id")


@dataclass(frozen=True)
class StackId:
    recording: RecordingId
    stack_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.recording, RecordingId):
            raise TypeError("recording must be a RecordingId")
        _require_text(self.stack_id, "stack_id")


@dataclass(frozen=True)
class Reason:
    """A stable machine-readable code and an explanation for the operator."""

    code: str
    explanation: str

    def __post_init__(self) -> None:
        _require_text(self.code, "code")
        _require_text(self.explanation, "explanation")


@dataclass(frozen=True)
class Finding:
    subject: RecordingId | StackId
    reason: Reason

    def __post_init__(self) -> None:
        if not isinstance(self.subject, (RecordingId, StackId)):
            raise TypeError("subject must identify a recording or stack")
        if not isinstance(self.reason, Reason):
            raise TypeError("reason must be a Reason")


@dataclass(frozen=True, kw_only=True)
class Measurement:
    """One finite absolute value, or the reason it is unavailable."""

    stack: StackId
    retained_percent: int | float | Decimal
    metric_id: str
    unit: str
    outcome: int | float | Reason
    roi_id: str | None = None
    aggregation_rule: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.stack, StackId):
            raise TypeError("stack must be a StackId")
        if isinstance(self.retained_percent, bool) or not (
            0 < self.retained_percent <= 100
        ):
            raise ValueError("retained_percent must be in (0, 100]")
        _require_text(self.metric_id, "metric_id")
        _require_text(self.unit, "unit")
        if self.roi_id is not None:
            _require_text(self.roi_id, "roi_id")
        if self.aggregation_rule is not None:
            _require_text(self.aggregation_rule, "aggregation_rule")
            if self.roi_id is not None:
                raise ValueError("a stack aggregation cannot identify a single ROI")
        if isinstance(self.outcome, Reason):
            return
        if isinstance(self.outcome, bool) or not isinstance(self.outcome, (int, float)):
            raise TypeError("outcome must be numeric or a Reason")
        if isinstance(self.outcome, float) and not isfinite(self.outcome):
            object.__setattr__(
                self,
                "outcome",
                Reason("non_finite_result", "The metric returned a non-finite value."),
            )

    @property
    def available(self) -> bool:
        return not isinstance(self.outcome, Reason)


class AnalysisPurpose(StrEnum):
    AUXILIARY_ABSOLUTE = "auxiliary_absolute"
    MAIN_PAIRED_COMPARISON = "main_paired_comparison"
    FULL_PARETO_FRONT = "full_pareto_front"


@dataclass(frozen=True)
class Eligibility:
    """A recording is eligible for this purpose when it has no exclusions."""

    recording: RecordingId
    purpose: AnalysisPurpose
    exclusions: tuple[Finding, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.recording, RecordingId):
            raise TypeError("recording must be a RecordingId")
        if not isinstance(self.purpose, AnalysisPurpose):
            raise TypeError("purpose must be an AnalysisPurpose")
        if not isinstance(self.exclusions, tuple):
            raise TypeError("exclusions must be a tuple of findings")
        for finding in self.exclusions:
            if not isinstance(finding, Finding):
                raise TypeError("each exclusion must be a Finding")
            subject = finding.subject
            recording = subject.recording if isinstance(subject, StackId) else subject
            if recording != self.recording:
                raise ValueError("exclusion belongs to a different recording")

    @property
    def eligible(self) -> bool:
        return not self.exclusions


class DatasetRole(StrEnum):
    PILOT = "pilot"
    MAIN = "main"


@dataclass(frozen=True)
class RegistryStack:
    id: StackId
    retained_percent: int | Decimal
    source_path: str
    path: Path
    selected_frame_count: int | None
    missing_reason: str | None
    metadata: dict[str, object]


@dataclass(frozen=True)
class RegistryRecording:
    id: RecordingId
    role: DatasetRole
    stacks: tuple[RegistryStack, ...]
    metadata: dict[str, object]
    roi: dict[str, object] | None


@dataclass(frozen=True)
class RegistrySession:
    session_id: str
    recordings: tuple[RegistryRecording, ...]
    metadata: dict[str, object]


@dataclass(frozen=True)
class RegistryObject:
    object_id: str
    sessions: tuple[RegistrySession, ...]
    metadata: dict[str, object]


@dataclass(frozen=True)
class Registry:
    path: Path
    expected_percentages: dict[DatasetRole, tuple[int | Decimal, ...]]
    objects: tuple[RegistryObject, ...]
    study_metadata: dict[str, object]
    sha256: str | None = None


@dataclass(frozen=True)
class VariantFinding:
    """Keep actual entries in source order, including all sides of a conflict."""

    recording: RecordingId
    retained_percent: int | Decimal | None
    reason: Reason
    sources: tuple[RegistryStack, ...]


@dataclass(frozen=True)
class ImageSize:
    width: int
    height: int

    def __post_init__(self) -> None:
        if any(type(n) is not int or n <= 0 for n in (self.width, self.height)):
            raise ValueError("image width and height must be positive integers")


class RegionPurpose(StrEnum):
    DETAIL = "detail"
    ON_OBJECT_NOISE = "on_object_noise"
    BACKGROUND_NOISE = "background_noise"
    LUNAR_CONTROL = "lunar_control"


@dataclass(frozen=True)
class Region:
    region_id: str
    purpose: RegionPurpose
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        _require_text(self.region_id, "region_id")
        if not isinstance(self.purpose, RegionPurpose):
            raise ValueError("unknown region purpose")
        if any(type(n) is not int for n in (self.x, self.y, self.width, self.height)):
            raise ValueError(
                "ROI rectangle coordinates and dimensions must be integers"
            )
        if min(self.x, self.y) < 0 or min(self.width, self.height) <= 0:
            raise ValueError("ROI needs a nonnegative origin and positive dimensions")

    def slices(self, size: ImageSize) -> tuple[slice, slice]:
        """Return half-open row and column slices checked against the source raster."""
        right, bottom = self.x + self.width, self.y + self.height
        if right > size.width or bottom > size.height:
            raise ValueError(f"region {self.region_id!r} extends outside {size}")
        return slice(self.y, bottom), slice(self.x, right)


@dataclass(frozen=True)
class RoiSelection:
    basis_stack_id: str
    size: ImageSize
    regions: tuple[Region, ...]
