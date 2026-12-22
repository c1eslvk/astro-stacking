"""Exploratory comparisons. No registry or scientific eligibility."""

import re
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from .analysis import contrast, lunar, planetary
from .analysis.recommendations import (
    Candidates,
    Decision,
    Point,
    Strategy,
    on_front,
    recommend,
)
from .domain import Reason, RecordingId, Region, RegionPurpose
from .storage.tiff import decode_tiff, inspect_tiff


@dataclass(frozen=True)
class Source:
    path: Path
    digest: str
    suggestion: int | None


def sources(paths: list[Path]) -> list[Source]:
    result = []
    sizes = set()
    hashes = set()
    pixels = set()
    import hashlib

    for path in paths:
        header = inspect_tiff(path, fingerprint=True)
        sizes.add(header.size)
        data = decode_tiff(path, expected_sha256=header.sha256)
        fingerprint = hashlib.sha256(data).digest()
        if fingerprint in pixels or header.sha256 in hashes:
            raise ValueError(f"Duplicate TIFF pixels: {path.name}")
        hashes.add(header.sha256)
        pixels.add(fingerprint)
        if len(sizes) > 1:
            raise ValueError(f"Different image dimensions: {path.name}")
        match = re.search(
            r"(?:^|[_ -])(?:(?:AS_P|p)0*(\d{1,3})%?|0*(\d{1,3})%)$", path.stem, re.I
        )
        p = int(match[1] or match[2]) if match else 0
        result.append(
            Source(path.resolve(), header.sha256, p if 0 < p <= 100 else None)
        )
    if len(result) < 2:
        raise ValueError("Select at least two TIFFs together.")
    return result


def measure(
    files: list[Source], target: str, regions: list[Region], labels: list[str]
) -> list[dict]:
    w, h = contrast.SIZES[target]
    n = 16 if target == "moon" else 8
    ordered = sorted(regions, key=lambda r: r.purpose)
    if [(r.purpose, r.width, r.height) for r in ordered] != [
        (RegionPurpose.DETAIL, w, h),
        (RegionPurpose.ON_OBJECT_NOISE, n, n),
    ]:
        raise ValueError(
            f"Use one {w} × {h} detail and one {n} × {n} on-object noise ROI."
        )
    a, b = ordered
    if a.x < b.x + n and b.x < a.x + w and a.y < b.y + n and b.y < a.y + h:
        raise ValueError("Keep the regions disjoint.")
    known = [int(v) for v in labels if v]
    if len(set(known)) != len(known) or any(not 1 <= p <= 100 for p in known):
        raise ValueError("Use unique percentages from 1 to 100 or blank.")
    rows = []
    for i, (file, label) in enumerate(zip(files, labels, strict=True), 1):
        rgb = decode_tiff(file.path, expected_sha256=file.digest)
        patches = []
        for r in ordered:
            patch = rgb[r.y : r.y + r.height, r.x : r.x + r.width].astype(float)
            if (
                patch.shape != (r.height, r.width, 3)
                or np.any(patch >= 65535)
                or np.any(patch.max(axis=2) == 0)
                or not np.ptp(planetary.intensity(patch))
            ):
                raise ValueError(
                    f"{file.path.name}: check bounds, clipping, shadows and flat regions."
                )
            patches.append(patch)
        d, s = patches
        noise = lunar.noise if target == "moon" else planetary.noise
        scores = [
            planetary.sharpness(d, a, {}),
            noise(s, b, {}),
            contrast.contrast(d, a, {"window_px": 5}),
        ]
        for score in scores:
            if isinstance(score, Reason):
                raise ValueError(score.explanation)
        rows.append(
            dict(
                id=str(i),
                path=str(file.path),
                sha256=file.digest,
                percent=int(label) if label else None,
                S=scores[0].score,
                N=scores[1].score,
                C=scores[2].score,
            )
        )
    ref = next((r for r in rows if r["percent"] == 100), None)
    if ref and len(known) == len(files):
        for row in rows:
            for key in "SNC":
                row["delta_" + key] = row[key] - ref[key]
    return rows


def select(
    rows: list[dict], target: str, strategy: Strategy, tolerance: float
) -> Decision:
    if target == "moon":
        return Decision((), "D84 · Lunar recommendations and front disabled.")
    points = tuple(
        Point(r["id"], str(r["percent"] or ""), r["S"], r["N"], False) for r in rows
    )
    front = tuple(replace(p, front=on_front(p, points)) for p in points)
    for r, p in zip(rows, front, strict=True):
        r["front"] = p.front
    return recommend(
        Candidates(
            "exploratory",
            RecordingId(target, "unspecified", "unspecified"),
            "exploratory",
            front,
        ),
        strategy,
        tolerance,
    )
