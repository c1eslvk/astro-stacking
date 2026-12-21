"""Independent scalar arithmetic for the D74 cross-check."""

from collections.abc import Sequence
from math import exp, fsum, sqrt


def codes(rgb: Sequence) -> list[list[float]]:
    return [
        [(2126 * int(r) + 7152 * int(g) + 722 * int(b)) / 10000 for r, g, b in row]
        for row in rgb
    ]


def sharpness(detail: Sequence) -> dict:
    """Separable smoothing followed by direct two-dimensional Sobel sums."""
    d = codes(detail)
    kernel = [exp(-2), 1.0, exp(-2)]

    def blur(line: list[float]) -> list[float]:
        return [
            fsum(line[i + j] * k for j, k in enumerate(kernel)) / fsum(kernel)
            for i in range(len(line) - 2)
        ]

    horizontal = [blur(row) for row in d]
    sm = list(zip(*(blur(list(col)) for col in zip(*horizontal))))

    def deriv(axis: int) -> list[list[float]]:
        return [
            [
                fsum(
                    sm[y + j][x + i] * ((i, j)[axis] - 1) * (1, 2, 1)[(j, i)[axis]]
                    for j in range(3)
                    for i in range(3)
                )
                / 8
                for x in range(len(sm[0]) - 2)
            ]
            for y in range(len(sm) - 2)
        ]

    gx, gy = deriv(0), deriv(1)
    sharp = fsum(x * x + y * y for xx, yy in zip(gx, gy) for x, y in zip(xx, yy)) / (
        len(gx) * len(gx[0])
    )
    return dict(detail=d, smooth=sm, gx=gx, gy=gy, score=sharp)


def noise(patch: Sequence) -> dict:
    """Orthogonal projection and enumeration of all unordered short-lag pairs."""
    return project(patch, 8, 21, [56, 56, 49, 49, 48, 48])


def project(patch: Sequence, side: int, second: int, counts: list[int]) -> dict:
    """Use centered odd coordinates and orthogonal square terms."""
    a = codes(patch)
    coords = [
        (2 * x - side + 1, 2 * y - side + 1) for y in range(side) for x in range(side)
    ]
    basis = list(
        zip(*[(1, x, y, x * x - second, x * y, y * y - second) for x, y in coords])
    )
    samples = sum(a, [])
    weights = [
        fsum(v * t for v, t in zip(samples, b)) / sum(t * t for t in b) for b in basis
    ]
    errors = [
        s - fsum(w * b[i] for w, b in zip(weights, basis))
        for i, s in enumerate(samples)
    ]
    r = [errors[i : i + side] for i in range(0, side**2, side)]
    pairs = {key: [] for key in [(1, 0), (0, 1), (1, 1), (1, -1), (2, 0), (0, 2)]}
    for i in range(side**2):
        for j in range(i):
            dx, dy = i % side - j % side, i // side - j // side
            if dx * dx + dy * dy <= 4:
                key = (dx, dy) if dx >= 0 else (-dx, -dy)
                pairs[key].append((errors[i] - errors[j]) ** 2)
    if [len(g) for g in pairs.values()] != counts:
        raise ArithmeticError("Unexpected independent pair counts")
    v = [fsum(g) / (2 * len(g)) for g in pairs.values()]
    return dict(patch=a, residual=r, components=v, score=sqrt(fsum(v) / 6))
