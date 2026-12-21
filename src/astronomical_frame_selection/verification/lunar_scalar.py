"""Independent D81/D82 checks with fixed lunar supports."""

from collections.abc import Sequence

from . import planetary_scalar


def reference(patch: Sequence, *, detail: bool) -> dict:
    side = 32 if detail else 16
    if len(patch) != side or any(len(row) != side for row in patch):
        raise ArithmeticError("Unexpected lunar patch dimensions")
    if detail:
        return planetary_scalar.sharpness(patch)
    # Mean square of odd coordinates from -15 through 15 is 85.
    return planetary_scalar.project(patch, 16, 85, [240, 240, 225, 225, 224, 224])
