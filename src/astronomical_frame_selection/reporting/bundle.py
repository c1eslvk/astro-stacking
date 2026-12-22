"""Portable, derived views of one immutable result snapshot."""

import csv
import json
from collections.abc import Iterator
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import wrap
from uuid import uuid4

import xlsxwriter
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from ..analysis.recommendations import Strategy
from ..storage.recommendations import from_snapshot
from ..storage.tiff import decode_tiff
from .figures import pages, render
from .recommendations import report


def records(data: dict) -> list[dict]:
    return [dict(field=k, value=v) for k, v in data.items()]


def sections(saved: dict) -> dict:
    tables = saved["tables"]
    settings = saved["settings"]
    sheets = {
        "Project": records(
            {
                k: saved.get(k)
                for k in (
                    "run_id",
                    "status",
                    "registry_path",
                    "started_utc",
                    "environment",
                    "stochastic",
                )
            }
            | {"registry_sha256": settings["registry"]["sha256"]}
        ),
        "Recordings": [
            dict(r["recording"], role=r["role"], roi=r["inspection"].get("roi"))
            for r in saved["recordings"]
        ],
        "Parameters": settings["metrics"],
        "Sharpness": [],
        "Noise": [],
        "Local contrast": [],
        "Other metrics": [],
        "Changes from 100": tables["comparisons"],
        "Sessions": tables["sessions"],
        "Objects": tables["objects"],
        "Pareto": tables["pareto"],
        "Recommendations": [],
        "Sensitivity": [],
        "Warnings": [r for r in tables["eligibility"] if not r["eligible"]],
    }
    for r in tables["measurements"]:
        metric = r["metric_id"]
        key = (
            "Local contrast"
            if "window_px" in r
            else "Sharpness"
            if ".gradient." in metric
            else "Noise"
            if ".residual." in metric
            else "Other metrics"
        )
        sheets[key].append(r)
        if (
            r["status"] != "available"
            or r.get("review_flags")
            or r.get("review_endpoints")
        ):
            sheets["Warnings"].append(r)
    groups = from_snapshot(saved)
    if groups:
        for strategy in Strategy:
            for r in csv.DictReader(StringIO(report(groups, strategy, 5))):
                for k, v in r.items():
                    if v and k in (
                        "sharpness_code2_per_px2",
                        "noise_code",
                        "noise_change_code",
                        "tolerance_percent",
                        "sharpness_loss_percent",
                    ):
                        r[k] = float(v)
                if r["scenario"] == "selection":
                    sheets["Recommendations"].append(r)
                elif strategy == Strategy.BALANCED:
                    sheets["Sensitivity"].append(r)
    return sheets


def plain(value: object) -> object:
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return value


def workbook(path: Path, sheets: dict) -> None:
    with xlsxwriter.Workbook(
        path, {"strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        head = book.add_format(
            {"bold": True, "font_color": "white", "bg_color": "#10475B"}
        )
        num = book.add_format({"num_format": "0.##############E+00"})
        for name, rows in sheets.items():
            sheet = book.add_worksheet(name)
            sheet.freeze_panes(1, 1)
            sheet.set_row(0, 23)
            if not rows:
                sheet.write(0, 0, "No applicable rows", head)
                sheet.set_column(0, 0, 26)
                continue
            keys = list(dict.fromkeys(k for r in rows for k in r))
            for j, k in enumerate(keys):
                sheet.write(0, j, k, head)
                width = len(k) + 4
                for i, row in enumerate(rows, 1):
                    v = plain(row.get(k))
                    if len(str(v)) > 32767:
                        raise ValueError(f"{name}.{k} exceeds the Excel cell limit.")
                    sheet.write(i, j, v, num if isinstance(v, float) else None)
                    width = max(width, len(str(v)) + 3)
                sheet.set_column(j, j, min(56, max(width, 15)))
            sheet.autofilter(0, 0, len(rows), len(keys) - 1)


def metric_pages(pdf: PdfPages, title: str, rows: list[dict], identity: str) -> None:
    """Keep each metric and its unit next to its source, including missing rows."""
    keys = [
        "object_id",
        "session_id",
        "recording_id",
        "percentage",
        "metric_id",
        "unit",
        "value",
    ]
    widths = [12, 19, 19, 9, 26, 15, 20]
    for offset in range(0, len(rows), 16):
        fig = Figure(figsize=(11.69, 8.27))
        fig.text(0.05, 0.92, title, size=20, color="#10475B", weight="bold")
        fig.text(
            0.05,
            0.87,
            "Signed differences use the same recording’s 100% stack. Full identifiers and precision are in the workbook and snapshot.",
            size=9,
        )
        grid = []
        for r in rows[offset : offset + 16]:
            cells = []
            for key, width in zip(keys, widths):
                value = r.get(key)
                label = str(plain(value)) if value is not None else "unavailable"
                if isinstance(value, float):
                    label = f"{value:.10g}"
                cells.append(label if len(label) <= width else label[: width - 1] + "…")
            grid.append(cells)
        ax = fig.add_axes((0.045, 0.08, 0.91, 0.75))
        ax.axis("off")
        height = (len(grid) + 1) / 17
        table = ax.table(
            cellText=grid,
            colLabels=[
                "Target",
                "Session",
                "Recording",
                "%",
                "Metric",
                "Unit",
                "Value",
            ],
            colWidths=[v / sum(widths) for v in widths],
            cellLoc="left",
            colLoc="left",
            bbox=[0, 1 - height, 1, height],
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        for (i, _), cell in table.get_celld().items():
            cell.set_edgecolor("white")
            cell.set_facecolor(
                "#10475B" if not i else "#E6F3F4" if i % 2 else "#F3F6F9"
            )
            cell.get_text().set_parse_math(False)
            if not i:
                cell.get_text().set_color("white")
        fig.text(0.05, 0.035, identity[:85], size=8, parse_math=False)
        fig.text(0.92, 0.035, str(pdf.get_pagecount() + 1), size=9)
        pdf.savefig(fig)


def text_pages(pdf: PdfPages, title: str, rows: list[dict], identity: str) -> None:
    lines = []
    for r in rows:
        line = "   |   ".join(
            f"{k}  {plain(v)}"
            for k, v in r.items()
            if v is not None and v != "" and k != "run_id"
        )
        lines.extend(wrap(line, 105) + [""])
    for start in range(0, len(lines), 47):
        fig = Figure(figsize=(8.27, 11.69))
        fig.text(
            0.07,
            0.94,
            "ASTRONOMICAL FRAME SELECTION     /     SAVED EVIDENCE",
            color="#008572",
            size=10,
            weight="bold",
        )
        fig.text(0.07, 0.89, title, size=21, weight="bold", color="#10475B")
        for i, line in enumerate(lines[start : start + 47]):
            fig.text(
                0.07,
                0.85 - i * 0.0166,
                line,
                size=7.6,
                family="DejaVu Sans Mono",
                parse_math=False,
            )
        fig.text(0.07, 0.035, identity[:85], size=8, parse_math=False)
        fig.text(0.9, 0.035, str(pdf.get_pagecount() + 1), size=9)
        pdf.savefig(fig)


def previews(saved: dict) -> Iterator[Figure]:
    for r in saved.get("recordings", []):
        images = []
        for item in r["inspection"]["headers"]:
            try:
                digest = item["header"]["sha256"]
                if not digest:
                    continue
                path = Path(item["stack"]["path"])
                rgb = decode_tiff(path, expected_sha256=digest)
                images.append(
                    (
                        path.name,
                        rgb[
                            :: max(1, max(rgb.shape) // 900),
                            :: max(1, max(rgb.shape) // 900),
                        ]
                        // 257,
                    )
                )
            except (OSError, ValueError, TypeError, KeyError):
                continue
            if len(images) == 2:
                fig = Figure(figsize=(11, 6), layout="constrained")
                fig.suptitle(
                    r["recording"]["recording_id"]
                    + " · first two available inputs · common display scale",
                    parse_math=False,
                )
                for ax, (name, img) in zip(fig.subplots(1, 2), images):
                    ax.imshow(img.astype("uint8"))
                    ax.set_title(
                        "\n".join(wrap(name, 45)), fontsize=9, parse_math=False
                    )
                    ax.axis("off")
                yield fig
                break


def bundle(
    root: Path,
    saved: dict,
    *,
    h3: dict | None = None,
    charts: Iterator[Figure] | None = None,
) -> Path:
    if any(
        (p / f).exists()
        for p in (root.resolve(), *root.resolve().parents)
        for f in ("run.json", "manifest.json", "report.json")
    ):
        raise ValueError("Choose a folder outside saved evidence.")
    identity = saved["run_id"]
    sheets = h3 if h3 is not None else sections(saved)
    target = root / ("report-" + uuid4().hex[:12])
    with TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp) / target.name
        folder.mkdir()
        workbook(folder / "results.xlsx", sheets)
        (folder / "snapshot.json").write_text(
            json.dumps(saved, ensure_ascii=False, default=str, indent=2),
            encoding="utf8",
        )
        with PdfPages(folder / "report.pdf") as pdf:
            text_pages(
                pdf,
                "Scope and interpretation",
                [
                    dict(
                        source=identity,
                        scope="Saved evidence only. Check status, protocol, units and exclusions. Blank entries are unavailable. Descriptive summaries do not establish significance. Noise and gradients are proxies. A24 expresses a preference only. See snapshot.json for complete provenance.",
                    )
                ]
                + sheets.get("Project", []),
                identity,
            )
            for title, rows in sheets.items():
                if title in (
                    "Sharpness",
                    "Noise",
                    "Local contrast",
                    "Changes from 100",
                    "Other metrics",
                ):
                    metric_pages(pdf, title, rows, identity)
                    continue
                if title not in ("Project", "Sensitivity"):
                    text_pages(
                        pdf,
                        title,
                        [r for r in rows if r.get("status") != "alternative"],
                        identity,
                    )
            if charts is None:
                charts = (
                    render(title, panels, identity)
                    for title, panels in pages(saved["tables"])
                )
            for i, fig in enumerate(charts, 1):
                fig.savefig(folder / f"figure-{i:03}.svg")
                pdf.savefig(fig)
            for fig in previews(saved):
                pdf.savefig(fig)
        folder.rename(target)
    return target
