"""Independent contrast reference from exact integer first and second moments."""

from math import sqrt
from statistics import median


def reference(patch: list[list[list[int]]], width: int) -> dict:
    codes = [[2126 * r + 7152 * g + 722 * b for r, g, b in row] for row in patch]
    n = width**2
    means, ratios = [], []
    for y in range(len(codes) - width + 1):
        m, c = [], []
        for x in range(len(codes[0]) - width + 1):
            values = [v for row in codes[y : y + width] for v in row[x : x + width]]
            total = sum(values)
            if total <= 0:
                raise ArithmeticError("Nonpositive window mean")
            m.append(total / (10000 * n))
            c.append(sqrt(n * sum(v * v for v in values) - total * total) / total)
        means.append(m)
        ratios.append(c)
    return dict(
        window_means=means,
        window_ratios=ratios,
        score=median(v for row in ratios for v in row),
    )
