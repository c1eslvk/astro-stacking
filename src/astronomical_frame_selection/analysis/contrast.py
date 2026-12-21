"""D76–D80 local RMS contrast on verified, unscaled RGB16 detail regions."""

from collections.abc import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from ..domain import Reason, RecordingId, Region, RegionPurpose
from .metrics import MetricDefinition, MetricTrace, Parameters
from .sharpness import Plane, intensity

PRIMARY = "detail.local_rms.v1"
WINDOWS = {PRIMARY: 5, "detail.local_rms_3.v1": 3, "detail.local_rms_7.v1": 7}
SIZES = {"jupiter": (14, 16), "saturn": (10, 12), "moon": (32, 32)}


def support(recording: RecordingId, regions: Sequence[Region]) -> Reason | None:
    size = SIZES.get(recording.object_id.casefold())
    if size is None:
        return Reason("unsupported_target", "Use Jupiter, Saturn or Moon for contrast.")
    if len(regions) != 1 or (regions[0].width, regions[0].height) != size:
        return Reason(
            "incomplete_support", f"Use one verified {size[0]} x {size[1]} detail ROI."
        )
    return None


def contrast(
    rgb: Plane, region: Region | None, parameters: Parameters
) -> MetricTrace | Reason:
    """Return a dimensionless median. Never change support by dropping dark windows."""
    width = int(parameters["window_px"])
    windows = sliding_window_view(intensity(rgb), (width, width))
    means = windows.mean(axis=(-2, -1))
    if np.any(means <= 0):
        return Reason(
            "nonpositive_window_mean",
            "A black window makes relative contrast undefined.",
        )
    deviations = windows - means[..., None, None]
    ratios = np.sqrt(np.mean(deviations**2, axis=(-2, -1))) / means
    # The mean of equal binary64 samples may differ by one rounding step.
    ratios[np.ptp(windows, axis=(-2, -1)) == 0] = 0
    return MetricTrace(
        float(np.median(ratios)), dict(window_means=means, window_ratios=ratios)
    )


def _definition(key: str, width: int) -> MetricDefinition:
    defaults = dict(
        window_px=width,
        stride_px=1,
        ddof=0,
        aggregation="median",
        scale="primary" if key == PRIMARY else "sensitivity",
        red_weight=0.2126,
        green_weight=0.7152,
        blue_weight=0.0722,
        **{f"{target}_size": f"{w}x{h}" for target, (w, h) in SIZES.items()},
    )

    def fixed(parameters: Parameters) -> None:
        if any(
            type(parameters[k]) is not type(v) or parameters[k] != v
            for k, v in defaults.items()
        ):
            raise ValueError("Contrast scale and definition are fixed by metric ID.")

    return MetricDefinition(
        key,
        "local_contrast",
        "ratio",
        RegionPurpose.DETAIL,
        contrast,
        defaults,
        fixed,
        support,
    )


CONTRAST = tuple(_definition(k, w) for k, w in WINDOWS.items())
