"""Shared GUI and CLI H3 reports from reviewed saved evidence only."""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure

from ..analysis.repeatability import Cohort, Tables, analyze
from ..runs import provenance
from ..storage.h3_sources import digest
from ..storage.repeatability import check_destination, prepare


def compute(cohort: Cohort, plan: dict) -> tuple[Tables, Tables | None]:
    primary = analyze(cohort)
    s, n = plan.get("sharpness_band", 0), plan.get("noise_band", 0)
    return primary, analyze(cohort, s, n) if s or n else None


def figure(tables: Tables, target: str, stratum: str) -> Figure:
    def selected(table: str) -> list[dict]:
        return [
            r
            for r in tables[table]
            if r["target"] == target
            and r["stratum"] == stratum
            and r.get("scope", "joint") == "joint"
        ]

    rows = selected("sessions")
    events = sorted(selected("coverage")[0]["common_recordings"])
    ps = sorted({r["percentage"] for r in selected("summary")})
    labels = [f"{p:g}%" for p in ps]
    fig = Figure(
        figsize=(max(10, len(ps) * 1.8), 6 + len(events) * 0.55), layout="constrained"
    )
    fig.suptitle(f"{target.title()}   /   {stratum}    ·    H3   /   change from 100%")
    axes = fig.subplots(2, 2, squeeze=False)
    for col, (key, title) in enumerate(
        [("S", "Sharpness (code²/px²)"), ("N", "Residual variation (code)")]
    ):
        ax, heat = axes[:, col]
        ax.axhline(0, color="#697885", ls="--", lw=1)
        ax.set_title(title)
        ax.set_xticks(range(len(ps)), labels)
        matrix = []
        lookup = {(r["event"], r["percentage"]): r for r in rows if r["metric"] == key}
        samples = selected("influence")
        for i, event in enumerate(events):
            line = [lookup.get((event, p)) for p in ps]
            matrix.append([v["direction"] if v else float("nan") for v in line])
            med = [v["median"] if v else float("nan") for v in line]
            (curve,) = ax.plot(range(len(ps)), med, "o-", label=event)
            points = [r for r in samples if r["metric"] == key and r["event"] == event]
            ax.scatter(
                [ps.index(r["percentage"]) for r in points],
                [r["change"] for r in points],
                color=curve.get_color(),
                s=14,
                alpha=0.45,
            )
            for j, v in enumerate(line):
                heat.text(
                    j, i, f"{v['median']:+.4g}" if v else "—", ha="center", va="center"
                )
        ax.legend(fontsize=8, ncol=2)
        heat.imshow(
            matrix,
            vmin=-1,
            vmax=1,
            aspect="auto",
            cmap=ListedColormap(["#ffd3ac", "#e1e6eb", "#a3dfec"]),
        )
        heat.set_xticks(range(len(ps)), labels)
        heat.set_yticks(
            range(len(events)),
            [
                f"{e} (n={selected('coverage')[0]['common_recordings'][e]})"
                for e in events
            ],
        )
        heat.set_title("Session medians · orange − / grey neutral / blue +")
    fig.supxlabel(
        "Configured stack percentage    ·    lines: medians    ·    dots: recordings    ·    — missing"
    )
    return fig


def export(plan: dict, root: Path) -> Path:
    cohort = prepare(plan)
    primary, sensitivity = compute(cohort, plan)
    root = root.resolve()
    check_destination(plan, root)
    root.mkdir(exist_ok=True, parents=True)
    name = datetime.now(timezone.utc).strftime("h3-%Y%m%dT%H%M%SZ-") + uuid4().hex[:12]
    with TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp) / name
        folder.mkdir()

        def save(filename: str, data: object) -> None:
            (folder / filename).write_text(
                json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2),
                encoding="utf-8",
            )

        save("h3.json", plan)
        save(
            "sensitivity.json",
            dict(
                sharpness_band=plan.get("sharpness_band", 0),
                noise_band=plan.get("noise_band", 0),
                tables=sensitivity,
            ),
        )
        for table, rows in primary.items():
            with (folder / f"h3_{table}.csv").open(
                "w", encoding="utf-8", newline=""
            ) as stream:
                writer = csv.DictWriter(
                    stream,
                    fieldnames=list(rows[0])
                    if rows
                    else [
                        "target",
                        "stratum",
                        "reason" if table == "exclusions" else "percentage",
                    ],
                )
                writer.writeheader()
                for row in rows:
                    writer.writerow(
                        {
                            k: json.dumps(v, ensure_ascii=False, allow_nan=False)
                            if isinstance(v, (dict, tuple, list))
                            else v
                            for k, v in row.items()
                        }
                    )
        figures = []
        for i, (target, stratum) in enumerate(sorted(cohort.groups), 1):
            fig = figure(primary, target, stratum)
            for ext in ("png", "pdf"):
                fig.savefig(folder / f"h3_{i:03d}.{ext}", dpi=140)
            figures.append(dict(index=i, target=target, stratum=stratum))
        save(
            "report.json",
            dict(
                report_id=name,
                method="H3.v1",
                environment=provenance(),
                figures=figures,
                sha256={p.name: digest(p) for p in folder.iterdir()},
            ),
        )
        folder.rename(root / name)
    return root / name
