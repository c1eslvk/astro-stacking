"""D81–D84 lunar surface measurements, with no recommendation eligibility."""

from collections.abc import Sequence
from dataclasses import replace

from ..domain import Reason, RecordingId, Region, RegionPurpose
from .contrast import CONTRAST
from .metrics import MetricDefinition, MetricTrace, Parameters
from .planetary import OFFSETS, RGB, residual_noise, sharpness
from .sharpness import Plane

SHARP = "moon.gradient.v1"
NOISE = "moon.residual.v1"
COUNTS = (240, 240, 225, 225, 224, 224)


def support(recording: RecordingId, regions: Sequence[Region]) -> Reason | None:
    if recording.object_id.casefold() != "moon":
        return Reason(
            "unsupported_target", "The lunar profile requires object ID moon."
        )
    if len(regions) != 1:
        return Reason(
            "incomplete_support", "Select one reviewed rectangle for this measurement."
        )
    region = regions[0]
    size = 32 if region.purpose == RegionPurpose.DETAIL else 16
    if (region.width, region.height) != (size, size):
        return Reason(
            "incomplete_support",
            f"Expected one {size} × {size} px {region.purpose.value} region.",
        )
    return None


def noise(
    rgb: Plane, region: Region | None, parameters: Parameters
) -> MetricTrace | Reason:
    return residual_noise(rgb, 16, COUNTS)


def fixed(parameters: Parameters) -> None:
    defaults = DETAIL if "sigma_px" in parameters else PLAIN
    if dict(parameters) != defaults or any(
        type(v) is not type(defaults[k]) for k, v in parameters.items()
    ):
        raise ValueError("Lunar measurement settings are fixed.")


DETAIL = dict(
    **RGB, size_px=32, gaussian_size=3, sigma_px=0.5, sobel_divisor=8, margin_px=2
)
PLAIN = dict(
    **RGB,
    size_px=16,
    center_px=7.5,
    polynomial_degree=2,
    offsets_px=str(OFFSETS),
    pair_counts=str(COUNTS),
    weight_per_offset=1 / 6,
)
LUNAR = (
    MetricDefinition(
        SHARP,
        "detail_sharpness",
        "code^2/px^2",
        RegionPurpose.DETAIL,
        sharpness,
        DETAIL,
        fixed,
        support,
    ),
    MetricDefinition(
        NOISE,
        "on_object_noise",
        "code",
        RegionPurpose.ON_OBJECT_NOISE,
        noise,
        PLAIN,
        fixed,
        support,
    ),
    *(replace(metric, check_support=support) for metric in CONTRAST),
)
