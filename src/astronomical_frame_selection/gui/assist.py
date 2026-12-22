"""Local search near user-selected terrain on one basis image."""

from dataclasses import replace

import numpy as np
from PySide6.QtWidgets import QMessageBox

from ..analysis.contrast import SIZES
from ..analysis.planetary import intensity
from ..domain import Region, RegionPurpose
from .editor import Editor


def propose(rgb: np.ndarray, target: str, seed: Region, others: list[Region]) -> Region:
    if target not in SIZES or seed.purpose not in (
        RegionPurpose.DETAIL,
        RegionPurpose.ON_OBJECT_NOISE,
    ):
        raise ValueError(
            "Select detail or on-object noise on Jupiter, Saturn or the Moon."
        )
    side = 16 if target == "moon" else 8
    detail = seed.purpose == RegionPurpose.DETAIL
    w, h = SIZES[target] if detail else (side, side)
    cx, cy = seed.x + (seed.width - w) // 2, seed.y + (seed.height - h) // 2
    peak = float(
        rgb[:: max(1, rgb.shape[0] // 512), :: max(1, rgb.shape[1] // 512)].max()
    )
    candidates = []
    for y in range(cy - 4, cy + 5):
        for x in range(cx - 4, cx + 5):
            if x < 2 or y < 2 or x + w + 2 > rgb.shape[1] or y + h + 2 > rgb.shape[0]:
                continue
            if any(
                x < r.x + r.width and x + w > r.x and y < r.y + r.height and y + h > r.y
                for r in others
            ):
                continue
            area = rgb[y - 2 : y + h + 2, x - 2 : x + w + 2]
            values = intensity(area.astype(float))
            if (
                area.max() >= 65535
                or values.min() <= peak * 0.12
                or values.min() < values.max() * 0.45
            ):
                continue
            tiles = np.array(
                [
                    p.mean()
                    for row in np.array_split(values, 3)
                    for p in np.array_split(row, 3, axis=1)
                ]
            )
            variation = float(np.ptp(tiles) / values.mean())
            if (detail and 0.015 <= variation <= 0.35) or (
                not detail and variation <= 0.06 and values.std() / values.mean() < 0.08
            ):
                candidates.append(((x - cx) ** 2 + (y - cy) ** 2, variation, x, y))
    if not candidates:
        raise ValueError(
            "No suitable neighborhood. Move away from edges, shadows, clipping or strong structure. Review manually."
        )
    _, _, x, y = min(candidates)
    return replace(seed, x=x, y=y, width=w, height=h)


def assist(editor: Editor, pixels: np.ndarray | None, target: str) -> None:
    i = editor.rows.currentRow()
    try:
        if pixels is None or i < 0:
            raise ValueError("Draw and select a rough region on the left image first.")
        rows = editor.regions.copy()
        rows[i] = propose(pixels, target, rows[i], rows[:i] + rows[i + 1 :])
        editor.reset(rows)
        editor.rows.setCurrentRow(i)
        editor.edited.emit()
        warning = {
            "saturn": "Confirm disk only, away from rings and their shadows.",
            "moon": "Check illuminated relief for detail and crater-free plain for noise.",
            "jupiter": "Check belt detail or a smooth zone away from the limb.",
        }
        QMessageBox.information(
            editor,
            "Pending suggestion",
            "Nearest illuminated, unclipped neighborhood with "
            + (
                "moderate structure."
                if rows[i].purpose == RegionPurpose.DETAIL
                else "low spatial variation."
            )
            + " "
            + warning[target]
            + " Adjust and verify on all stacks.",
        )
    except ValueError as exc:
        QMessageBox.warning(editor, "ROI assistance", str(exc))
