"""Known-value checks for the analysis pipeline before pilot metric selection."""

import numpy as np
from numpy.typing import NDArray

from ..domain import Region, RegionPurpose
from .metrics import MetricDefinition, Parameters


def _red_mean(
    pixels: NDArray[np.float64], region: Region | None, parameters: Parameters
) -> float:
    """Arithmetic mean of the stored red samples in the supplied image or rectangle."""
    return float(pixels[:, :, 0].mean())


DIAGNOSTICS = (
    MetricDefinition(
        "diagnostic.stack_red_mean",
        "diagnostic_red_mean",
        "ADU",
        None,
        _red_mean,
        {},
        lambda _: None,
    ),
    MetricDefinition(
        "diagnostic.detail_red_mean",
        "diagnostic_red_mean",
        "ADU",
        RegionPurpose.DETAIL,
        _red_mean,
        {},
        lambda _: None,
    ),
)
