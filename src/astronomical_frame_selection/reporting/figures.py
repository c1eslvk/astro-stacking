"""Plot measured points without interpolation or pooling recordings across sessions."""

from collections import defaultdict
from collections.abc import Iterator
from decimal import Decimal
from fractions import Fraction
from itertools import batched

from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.transforms import Bbox

from ..analysis.contrast import PRIMARY, WINDOWS
from .tables import Row, Tables

type Panel = tuple[str, list[Row]]


def pages(tables: Tables) -> Iterator[tuple[str, tuple[Panel, ...]]]:
    groups = defaultdict(lambda: defaultdict(list))
    excluded = {
        (row["object_id"], row["session_id"], row["role"], row["recording_id"])
        for row in tables["eligibility"]
        if row["purpose"] == "main_paired_comparison" and not row["eligible"]
    }
    for name in ("measurements", "comparisons", "pareto", "sessions"):
        for row in tables[name]:
            scope = (
                row["object_id"],
                row["session_id"],
                row["role"],
                row.get("recording_id"),
            )
            key = (name, row.get("statistic"), row.get("metric_id"), row.get("roi_id"))
            groups[scope][key].append(row)
    for scope, panels in groups.items():
        title = " / ".join(str(item) for item in scope if item is not None)
        if scope in excluded and scope[2] == "main":
            title += " · auxiliary only"
        for batch in batched(panels.items(), 6):
            yield title, tuple((key[0], rows) for key, rows in batch)


def display_axis(axis: Axes, dimension: str, values: list) -> list[float]:
    """Use ordered categories when a linear display would lose distinct values."""
    exact = []
    for value in values:
        if isinstance(value, dict):
            value = Fraction(value["numerator"], value["denominator"])
        elif isinstance(value, str):
            value = Decimal(value)
        exact.append(value)

    ordered = sorted(set(exact))
    # Leave room for tick calculations, margins and subtraction of the limits.
    if all(v == 0 or 1e-100 <= abs(v) <= 1e100 for v in ordered):
        numbers = [float(v) for v in ordered]
        if all(
            b - a > 1e-12 * max(abs(a), abs(b)) for a, b in zip(numbers, numbers[1:])
        ):
            return [float(v) for v in exact]

    positions = {v: float(i) for i, v in enumerate(ordered)}
    labels = []
    for index, value in enumerate(ordered, 1):
        label = str(value)
        if len(label) > 22:
            magnitude = (
                Decimal(value.numerator) / Decimal(value.denominator)
                if isinstance(value, Fraction)
                else Decimal(value)
            )
            label = f"#{index} ≈ {magnitude:.5E}"
        labels.append(label)
    target = axis.xaxis if dimension == "x" else axis.yaxis
    target.set_ticks(list(positions.values()), labels=labels)
    target.set_label_text(
        target.get_label_text() + "\nOrdered values · exact values in CSV"
    )
    return [positions[v] for v in exact]


def draw_front(ax: Axes, rows: list[Row]) -> None:
    first = rows[0]
    ax.set_xlabel(f"Sharpness {first['sharpness_id']} ({first['sharpness_unit']})")
    ax.set_ylabel(f"Noise {first['noise_id']} ({first['noise_unit']})")
    xs = display_axis(ax, "x", [r["sharpness"] for r in rows])
    ys = display_axis(ax, "y", [r["noise"] for r in rows])
    points = defaultdict(list)
    for x, y, row in zip(xs, ys, rows, strict=True):
        points[x, y, row["on_front"]].append(str(row["percentage"]))
    labels = set()
    for (x, y, member), percentages in points.items():
        label = "Front" if member else "Dominated"
        ax.scatter(
            x,
            y,
            marker="o" if member else "x",
            color="#00695c" if member else "#964520",
            label=label if label not in labels else None,
        )
        labels.add(label)
        ax.annotate(
            ", ".join(percentages) + "%",
            (x, y),
            xytext=(0, 6),
            textcoords="offset points",
            ha="center",
        )
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1, 1))
    ax.set_title(f"Pareto membership · {len(rows)} variants")


def draw_values(ax: Axes, name: str, rows: list[Row]) -> None:
    first = rows[0]
    kind = first.get("statistic", name)
    label = {
        "measurements": "Absolute",
        "comparisons": "Change from 100%",
        "median_change": "Median change",
        "recurrence": "Front recurrence",
    }[kind]
    roi = f" / {first['roi_id']}" if first.get("roi_id") else ""
    metric = first.get("metric_id") or "Recurrence"
    if metric in WINDOWS:
        size = WINDOWS[metric]
        metric = f"Contrast {size}×{size} " + (
            "primary" if metric == PRIMARY else "sensitivity"
        )
        if kind in ("comparisons", "median_change"):
            ax.axhline(0, color="#777777", linewidth=0.8, linestyle="--")
    ax.set_ylabel(f"{metric} ({first['unit']})")
    ax.set_xlabel("Configured frames (%)")
    available = [r for r in rows if r["status"] == "available"]
    ax.set_title(f"{label}{roi} · {len(available)}/{len(rows)} rows available")
    xs = display_axis(ax, "x", [row["percentage"] for row in rows])
    ax.set_xticks(sorted(set(xs)))
    if kind == "recurrence":
        ax.set_ylim(-0.05, 1.15)
    if not available:
        ax.text(0.5, 0.5, "Unavailable", transform=ax.transAxes, ha="center")
        ax.set_yticks([])
        return
    ys = iter(display_axis(ax, "y", [row["value"] for row in available]))
    for x, row in zip(xs, rows, strict=True):
        if row["status"] != "available":
            continue
        y = next(ys)
        ax.scatter(x, y, color="#185580")
        if "count" in row:
            note = (
                f"{row['numerator']}/{row['count']}"
                if kind == "recurrence"
                else f"n={row['count']}"
            )
            ax.annotate(
                note, (x, y), xytext=(0, 6), textcoords="offset points", ha="center"
            )


def _space_session_labels(ax: Axes) -> None:
    """Keep summary labels clear of nearby labels and markers in display space."""
    # Measure after constrained layout. Keep offsets in points for both PDF and PNG.
    scale = ax.figure.dpi / 72
    labels = sorted(ax.texts, key=lambda text: text.xy[0])
    occupied = [
        Bbox.from_bounds(x - 4 * scale, y - 4 * scale, 8 * scale, 8 * scale)
        for x, y in ax.transData.transform([label.xy for label in labels])
    ]
    for label in labels:
        x, y = ax.transData.transform(label.xy)
        width, height = label.get_window_extent().size
        step = height / scale + 4
        candidates = []
        for level in range(3):
            distance = 7 + level * step
            for offset in (distance, -distance):
                bottom = y + offset * scale - (height if offset < 0 else 0)
                bounds = Bbox.from_bounds(x - width / 2, bottom, width, height)
                if bounds.y0 >= ax.bbox.y0 and bounds.y1 <= ax.bbox.y1:
                    candidates.append(
                        (
                            bounds.padded(2 * scale).count_overlaps(occupied),
                            offset,
                            bounds,
                        )
                    )
        if candidates:
            _, offset, bounds = min(candidates, key=lambda item: item[0])
            label.set_position((0, offset))
            label.set_verticalalignment("bottom" if offset > 0 else "top")
            occupied.append(bounds)


def render(title: str, panels: tuple[Panel, ...], run_id: str) -> Figure:
    columns = min(2, len(panels))
    height = (len(panels) + columns - 1) // columns
    figure = Figure(figsize=(6 * columns, 3.6 * height + 0.7), layout="constrained")
    figure.suptitle(f"{title}\n{run_id}", fontsize=11, parse_math=False)
    for index, (name, rows) in enumerate(panels, 1):
        ax = figure.add_subplot(height, columns, index)
        ax.grid(alpha=0.2)
        ax.set_axisbelow(True)
        ax.margins(0.18, 0.25)
        if name == "pareto":
            draw_front(ax, rows)
        else:
            draw_values(ax, name, rows)
        for text in (ax.title, ax.xaxis.label, ax.yaxis.label):
            text.set_parse_math(False)
    summaries = [
        ax
        for ax, (name, _) in zip(figure.axes, panels, strict=True)
        if name == "sessions" and ax.collections and ax.texts
    ]
    if summaries:
        figure.draw_without_rendering()
        for ax in summaries:
            _space_session_labels(ax)
    return figure
