import csv
import hashlib
import json
import logging
from io import BytesIO
from pathlib import Path
from threading import Event

import pytest
from test_workflow import KEYS, PARETO, catalog, registry_fixture

from astronomical_frame_selection import runs
from astronomical_frame_selection.reporting.figures import pages, render
from astronomical_frame_selection.runs import analyze_and_save, read_run


def rows(directory: Path, name: str) -> list[dict]:
    with (directory / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_historical_exports(tmp_path):
    path = registry_fixture(tmp_path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    image = tmp_path / "first-25.tif"
    image_digest = hashlib.sha256(image.read_bytes()).hexdigest()

    def change(event):
        if event.stage == "inspect":
            path.write_text("{}")

    directory = analyze_and_save(
        path,
        catalog(),
        KEYS,
        output_root=tmp_path / "runs",
        recordings=["first", "second"],
        pareto=PARETO,
        progress=change,
        stochastic={"generator": "fixture", "seed": 42, "parameters": {}},
    )
    image.unlink()
    data = read_run(directory)
    assert data["status"] == "complete"
    assert data["settings"]["registry"]["sha256"] == digest
    assert data["settings"]["metrics"][0]["parameters"] == {"channel": 0}
    assert data["stochastic"]["seed"] == 42
    inspection = data["recordings"][0]["inspection"]
    assert inspection["headers"][0]["header"]["sha256"] == image_digest
    assert inspection["verified"] and inspection["roi"]["regions"][0]["x"] == 1
    assert data["environment"]["versions"]["matplotlib"]
    assert set(data["artifacts"]) == {p.name for p in directory.iterdir()} - {
        "run.json"
    }
    assert data["export_sha256"] == {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
        for name in data["artifacts"]
        if name != "run.log"
    }
    for name, saved in data["tables"].items():
        exported = rows(directory, name)
        assert len(exported) == len(saved) > 0
        assert all(r["run_id"] == directory.name for r in exported)
    first, zero, missing = rows(directory, "comparisons")[:3]
    assert (first["value"], first["reference_stack_id"], first["unit"]) == (
        "-399.0",
        "100",
        "ADU",
    )
    assert zero["value"] == "0.0"
    assert (missing["value"], missing["status"], missing["reason"]) == (
        "",
        "unavailable",
        "missing_roi",
    )
    assert rows(directory, "measurements")[0]["value"] == "501.0"
    assert rows(directory, "eligibility")[0]["eligible"] == "True"
    assert rows(directory, "pareto")[0]["on_front"] == "False"
    summary = rows(directory, "sessions")[0]
    assert summary["value"] == "1/2"
    assert (float(summary["minimum"]), float(summary["maximum"])) == (-399, 400)
    assert (summary["negative"], summary["positive"], summary["zero"]) == (
        "1",
        "1",
        "0",
    )
    assert rows(directory, "objects")[0]["selected_recording_count"] == "2"
    assert data["tables"]["sessions"][0]["value"] == dict(numerator=1, denominator=2)
    assert rows(directory, "sessions")[-1]["numerator"] == "1"
    assert rows(directory, "sessions")[-1]["count"] == "2"
    assert (directory / "figure-0001.png").read_bytes().startswith(b"\x89PNG")
    pdf = (directory / "figure-0001.pdf").read_bytes()
    assert pdf.startswith(b"%PDF") and b"/Subtype /Image" not in pdf
    title, panels = next(pages(data["tables"]))
    figure = render(title, panels, directory.name)
    assert figure.axes[0].collections[0].get_offsets().tolist() == [[25, 501]]
    assert "ADU" in figure.axes[0].get_ylabel()
    assert "missing_roi" in (directory / "run.log").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "stage,count", [("metric", 1), ("aggregate", 1), ("export", 2)]
)
def test_stop(tmp_path, stage, count):
    flag = Event()

    def stop(event):
        if event.stage == stage and event.completed == count:
            flag.set()

    directory = analyze_and_save(
        registry_fixture(tmp_path),
        catalog(),
        KEYS,
        recordings="first",
        pareto=PARETO,
        output_root=tmp_path,
        progress=stop,
        cancel=flag,
    )
    data = read_run(directory)
    assert data["status"] == "cancelled" and data["stopped_at"]["stage"] == stage
    assert data["tables"]["measurements"]
    assert bool(data["tables"]["sessions"]) == (stage == "export")
    assert bool(data["tables"]["pareto"]) == (stage != "metric")
    assert len(list(directory.glob("*.csv"))) == (2 if stage == "export" else 0)
    assert not list(directory.glob("*.part"))


def test_failed_publication_preserves_history(tmp_path, monkeypatch):
    path = registry_fixture(tmp_path)
    root = tmp_path / "results"
    flag = Event()
    flag.set()
    previous = analyze_and_save(path, catalog(), KEYS, output_root=root, cancel=flag)
    original = (previous / "run.json").read_bytes()
    write = runs.write_csv

    def fail(temp, name, values):
        write(temp, name, values)
        if name == "comparisons":
            raise OSError("writer failed")

    monkeypatch.setattr(runs, "write_csv", fail)
    with pytest.raises(OSError, match="writer failed"):
        analyze_and_save(path, catalog(), KEYS, output_root=root, pareto=PARETO)
    assert (previous / "run.json").read_bytes() == original
    (directory,) = set(root.iterdir()) - {previous}
    data = read_run(directory)
    assert data["status"] == "failed" and data["artifacts"] == [
        "measurements.csv",
        "run.log",
    ]
    assert set(data["export_sha256"]) == {"measurements.csv"}
    assert not (directory / "comparisons.csv").exists() and not list(
        directory.glob("*.part")
    )
    assert data["tables"]["sessions"][0]["count"] == 2
    assert data["tables"]["sessions"][0]["exclusions"]
    assert "Traceback" in (directory / "run.log").read_text(encoding="utf-8")


def test_fatal_during_measurement(tmp_path):
    def fail(event):
        if event.stage == "metric" and event.completed:
            raise RuntimeError("interrupted metric")

    root = tmp_path / "results"
    with pytest.raises(RuntimeError, match="interrupted metric"):
        analyze_and_save(
            registry_fixture(tmp_path), catalog(), KEYS, output_root=root, progress=fail
        )
    (directory,) = root.iterdir()
    data = read_run(directory)
    assert data["status"] == "failed"
    assert data["tables"]["measurements"][0]["value"] == 300
    assert not data["tables"]["comparisons"]


def test_empty_denominator_and_auxiliary_values(tmp_path):
    path = registry_fixture(tmp_path)
    flag = Event()

    def before_figures(event):
        if event.stage == "export" and event.completed == 6:
            flag.set()

    directory = analyze_and_save(
        path,
        catalog(),
        KEYS,
        recordings="absent",
        output_root=tmp_path,
        progress=before_figures,
        cancel=flag,
        pareto=PARETO,
    )
    recurrence = rows(directory, "sessions")[-1]
    assert recurrence["count"] == recurrence["numerator"] == "0"
    assert recurrence["value"] == "" and recurrence["reason"] == "no_eligible_fronts"
    assert read_run(directory)["diagnostics"]["excluded_purposes"] == 2
    assert rows(directory, "measurements")[0]["value"] == "300.0"
    assert rows(directory, "comparisons")[0]["reason"] == "reference_unavailable"


def test_invalid_configuration_records_failure(tmp_path):
    root = tmp_path / "runs"
    with pytest.raises(ValueError, match="unknown metric"):
        analyze_and_save(
            registry_fixture(tmp_path), catalog(), {"invalid": {}}, output_root=root
        )
    (directory,) = root.iterdir()
    data = read_run(directory)
    assert data["status"] == "failed"
    assert data["recordings"] == []
    assert data["artifacts"] == ["run.log"]
    assert "unknown metric" in data["error"]


def empty_registry(root: Path) -> Path:
    path = registry_fixture(root)
    doc = json.loads(path.read_text())
    doc["objects"] = []
    path.write_text(json.dumps(doc))
    return path


@pytest.mark.parametrize("when", ["start", "finish"])
def test_review_log_failure(tmp_path, monkeypatch, when):
    original = logging.FileHandler._open

    def broken(handler):
        stream = original(handler)
        write = stream.write

        def fail(message):
            if f"INFO {when} " in message:
                raise OSError("injected log write failure")
            return write(message)

        stream.write = fail
        return stream

    monkeypatch.setattr(logging.FileHandler, "_open", broken)
    monkeypatch.setattr(logging, "raiseExceptions", False)
    root = tmp_path / "runs"
    with pytest.raises(OSError, match="injected log write failure"):
        analyze_and_save(empty_registry(tmp_path), catalog(), KEYS, output_root=root)
    (directory,) = root.iterdir()
    data = read_run(directory)
    assert data["status"] == "failed"
    assert "injected log write failure" in data["error"]
    assert "run.log" not in data["artifacts"]
    assert len(data["artifacts"]) == (6 if when == "finish" else 0)
    assert not list(directory.glob("*.part"))


def test_review_provenance_before_outputs(tmp_path, monkeypatch):
    root = tmp_path / "custom"
    original = runs.provenance

    def inspect():
        return dict(original(), dirty=any(root.rglob("*")))

    monkeypatch.setattr(runs, "provenance", inspect)
    path = empty_registry(tmp_path)
    first = analyze_and_save(path, catalog(), KEYS, output_root=root)
    assert read_run(first)["environment"]["dirty"] is False
    second = analyze_and_save(path, catalog(), KEYS, output_root=root)
    assert read_run(second)["environment"]["dirty"] is True


def test_review_incomplete_manifest(tmp_path):
    (tmp_path / "run.json").write_text(
        '{"format_version":1,"status":"complete","tables":{}}'
    )
    with pytest.raises(ValueError):
        read_run(tmp_path)


@pytest.mark.parametrize(
    "field", ["settings", "environment", "tables", "artifacts", "batch_summarized"]
)
def test_review_invalid_complete_run(tmp_path, field):
    directory = analyze_and_save(
        empty_registry(tmp_path), catalog(), KEYS, output_root=tmp_path
    )
    data = read_run(directory)
    assert data["tables"]["measurements"] == []
    data[field] = {} if field in ("settings", "environment", "tables") else None
    (directory / "run.json").write_text(json.dumps(data))
    with pytest.raises(ValueError):
        read_run(directory)


@pytest.mark.parametrize(
    "high,low",
    [(10**400, 1), (1e308, -1e308), (2**53 + 1, 2**53)],
    ids=["large_integer", "extreme_range", "adjacent_integers"],
)
def test_review_plot_extremes(high, low):
    front = [
        dict(
            sharpness=x,
            noise=1,
            percentage=p,
            on_front=p == 25,
            sharpness_id="sharp",
            noise_id="noise",
            sharpness_unit="ADU",
            noise_unit="ADU",
        )
        for x, p in [(high, 25), (low, 100)]
    ]
    values = [
        dict(
            metric_id="sharp",
            unit="ADU",
            percentage=r["percentage"],
            status="available",
            value=r["sharpness"],
        )
        for r in front
    ]
    figure = render(
        "synthetic", (("pareto", front), ("measurements", values)), "review"
    )
    for fmt in ("png", "pdf"):
        figure.savefig(BytesIO(), format=fmt)
    for axis, dimension in zip(figure.axes, (0, 1), strict=True):
        positions = [c.get_offsets().tolist()[0][dimension] for c in axis.collections]
        assert (
            len(positions) == 2
            and None not in positions
            and positions[0] > positions[1]
        )
    assert front[0]["sharpness"] == high and values[1]["value"] == low
    assert "Ordered values" in figure.axes[0].get_xlabel()
    assert "Ordered values" in figure.axes[1].get_ylabel()


@pytest.mark.parametrize(
    "count, numerator", [(2, 2), (8, 8), (128, 128), (1000, 0), (1234, 617)]
)
def test_session_labels_clear_at_equal_values(count, numerator):
    from itertools import combinations

    from matplotlib.backends.backend_agg import FigureCanvasAgg

    rows = [
        dict(
            statistic="recurrence",
            percentage=p,
            unit="proportion",
            count=count,
            numerator=numerator,
            value=numerator / count,
            status="available",
        )
        for p in (5, 10, 25, 50, 75, 100)
    ]
    changes = [
        dict(row, statistic="median_change", metric_id="sharp", unit="ADU", value=0)
        for row in rows
    ]
    fig = render("synthetic", (("sessions", changes), ("sessions", rows)), "test")
    for fmt in ("png", "pdf"):
        output = BytesIO()
        fig.savefig(output, format=fmt, dpi=150)
        assert output.tell() > 0
    fig.set_dpi(150)
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    for ax in fig.axes:
        assert len(ax.texts) == 6
        bounds = [text.get_window_extent(canvas.get_renderer()) for text in ax.texts]
        assert all(ax.bbox.y0 <= b.y0 < b.y1 <= ax.bbox.y1 for b in bounds)
        assert not any(a.overlaps(b) for a, b in combinations(bounds, 2))
        assert not any(
            b.contains(*ax.transData.transform(text.xy))
            for b in bounds
            for text in ax.texts
        )
