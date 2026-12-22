"""Windowed launcher with an explicit synthetic distribution self-check."""

import json
import os
import sys
import traceback
from pathlib import Path
from tempfile import mkdtemp
from threading import Event


def check(root: Path) -> None:
    import numpy as np
    import tifffile
    from PySide6.QtWidgets import QApplication

    from astronomical_frame_selection.domain import (
        ImageSize,
        Region,
        RegionPurpose,
        RoiSelection,
    )
    from astronomical_frame_selection.gui.window import ReviewWindow
    from astronomical_frame_selection.reporting.bundle import bundle
    from astronomical_frame_selection.runs import read_run, run_profile
    from astronomical_frame_selection.storage.registry import read_registry
    from astronomical_frame_selection.storage.roi import save_roi

    app = QApplication([])
    window = ReviewWindow()
    window.show()
    app.processEvents()
    out = Path(mkdtemp(prefix="Łódź test ", dir=root))
    rgb = np.random.default_rng(42).integers(
        10000, 30000, (100, 100, 3), dtype=np.uint16
    )
    paths = [out / "księżyc p25.tif", out / "obraz p100.tif"]
    for i, path in enumerate(paths):
        tifffile.imwrite(path, rgb + i)
    quick = window.quick
    window.tabs.setCurrentIndex(4)
    quick.load(paths)
    regions = [
        Region("d", RegionPurpose.DETAIL, 20, 20, 14, 16),
        Region("n", RegionPurpose.ON_OBJECT_NOISE, 60, 60, 8, 8),
    ]
    quick.editor.reset(regions)
    quick.confirm()
    quick.review.setChecked(True)
    quick.compare()
    quick.canvas.draw()
    if not quick.rows or not quick.decision.winners:
        raise RuntimeError(quick.note.text())
    stacks = [
        dict(stack_id=str(p), retained_percent=p, path=f.name)
        for p, f in zip((25, 100), paths)
    ]
    record = dict(recording_id="test", dataset_role="main", stacks=stacks)
    project = out / "próba.json"
    project.write_text(
        json.dumps(
            dict(
                format_version=1,
                study_settings=dict(expected_percentages=dict(main=[25, 100])),
                objects=[
                    dict(
                        object_id="jupiter",
                        sessions=[dict(session_id="test", recordings=[record])],
                    )
                ],
            )
        ),
        encoding="utf8",
    )
    registry = read_registry(project)
    identity = registry.objects[0].sessions[0].recordings[0].id
    save_roi(
        registry,
        identity,
        RoiSelection("100", ImageSize(100, 100), tuple(regions)),
        reviewed={str(p): f.digest for p, f in zip((25, 100), quick.files)},
    )
    window.open_registry(project)
    run = run_profile(project, None, out, lambda _: None, Event(), profile="planetary")
    saved = read_run(run)
    window.results.open(run)
    if saved["status"] != "complete" or len(saved["tables"]["pareto"]) != 2:
        raise RuntimeError(str(saved["diagnostics"]))
    for point in saved["tables"]["pareto"]:
        row = next(r for r in quick.rows if r["percent"] == int(point["percentage"]))
        if (row["S"], row["N"]) != (point["sharpness"], point["noise"]):
            raise ValueError("Profile mismatch")
    folder = bundle(out, saved)
    if not list(folder.glob("*.svg")) or not all(
        (folder / name).stat().st_size for name in ("results.xlsx", "report.pdf")
    ):
        raise RuntimeError("Missing exports")
    window.close()
    (root / "passed.txt").write_text(str(folder), encoding="utf8")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--self-check":
        root = Path(sys.argv[2])
        try:
            check(root)
        except Exception:
            (root / "failed.txt").write_text(traceback.format_exc(), encoding="utf8")
            sys.exit(1)
    else:
        if getattr(sys, "frozen", False):
            temp = Path(sys.executable).parent / "temp"
            temp.mkdir(exist_ok=True)
            for k in ("TEMP", "TMP", "TMPDIR", "MPLCONFIGDIR"):
                os.environ[k] = str(temp)
        from astronomical_frame_selection.gui import main

        sys.exit(main())
