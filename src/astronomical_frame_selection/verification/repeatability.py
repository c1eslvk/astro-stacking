"""Independent sign-frequency checks for D87, without enumerating pairs."""

from collections import Counter
from math import comb


def verify(signs: list[tuple[int, ...]], counts: dict[str, int]) -> None:
    frequencies = Counter(signs)
    total = comb(len(signs), 2)
    same = sum(comb(n, 2) for vector, n in frequencies.items() if 0 not in vector)
    # Opposite nonzero signs in either coordinate. Subtract double conflicts.
    opposite = 0
    if signs:
        for column in zip(*signs, strict=True):
            opposite += column.count(1) * column.count(-1)
        if len(signs[0]) == 2:
            opposite -= sum(
                frequencies[(1, k)] * frequencies[(-1, -k)] for k in (-1, 1)
            )
    if counts != {
        "agree": same,
        "conflict": opposite,
        "neutral": total - same - opposite,
    }:
        raise ArithmeticError("H3 pair enumeration disagrees with sign frequencies.")
