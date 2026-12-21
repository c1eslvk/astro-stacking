"""Synthetic fixtures only. Do not open the project observations."""

import csv
import hashlib
import json
from itertools import product
from pathlib import Path
from threading import Event
from zipfile import ZipFile

import pytest
from test_cli import invoke
from test_lunar import lunar_fixture
from test_planetary import planet_fixture

from astronomical_frame_selection.analysis.repeatability import (
    Clip,
    Cohort,
    analyze,
    classify,
)
from astronomical_frame_selection.reporting.repeatability import export
from astronomical_frame_selection.runs import run_profile
from astronomical_frame_selection.storage.h3_sources import read_source
from astronomical_frame_selection.storage.repeatability import draft, load, prepare
from astronomical_frame_selection.verification.repeatability import verify


def cohort(groups):
    events = {}
    for event, rows in groups.items():
        events[event] = [
            Clip(
                "jupiter",
                event,
                str(i),
                "test",
                "main",
                "test",
                (25, 100),
                {k: {25: v, 100: 0} for k, v in zip(("S", "N"), row)},
            )
            for i, row in enumerate(rows)
        ]
    return Cohort((25, 100), {("jupiter", "a"): events})


def joint(tables):
    return {r["metric"]: r for r in tables["summary"] if r["scope"] == "joint"}


def test_example_and_boundary():
    c = cohort({"A": [(12, 3)] * 3, "B": [(8, 2)] * 4, "C": [(5, -1)] * 3})
    result = analyze(c)
    rows = joint(result)
    assert rows["S"]["agreement_pct"] == 100
    assert rows["S"]["first_neutral"] == 5
    assert rows["N"]["spread"] == 4
    assert rows["SN"]["agree"] == 1 and rows["SN"]["conflict"] == 2
    assert rows["SN"]["status"] == "conflicting"
    assert result["coverage"][0]["conflicting"] == 1
    assert not result["coverage"][0]["d02_deviation"]
    trial = joint(analyze(c, noise_band=1))
    assert trial["SN"]["status"] == "indeterminate"
    assert trial["SN"]["neutral"] == 2 and trial["SN"]["agree"] == 1
    assert all(r["percentage"] != 100 for r in result["pairs"])


def test_all_729_three_event_sign_arrangements():
    for vectors in product(product([-1, 0, 1], repeat=2), repeat=3):
        counts = dict(agree=0, neutral=0, conflict=0)
        for i, j in ((0, 1), (0, 2), (1, 2)):
            counts[classify(vectors[i], vectors[j])] += 1
        verify(list(vectors), counts)
    with pytest.raises(ArithmeticError):
        verify([(1, 1), (1, 1)], dict(agree=0, neutral=1, conflict=0))


@pytest.mark.parametrize(
    "k,label",
    [(0, "insufficient"), (1, "insufficient"), (2, "preliminary"), (3, "descriptive")],
)
def test_coverage(k, label):
    c = cohort({str(i): [(2, -1)] if i < k else [] for i in range(3)})
    data = analyze(c)
    sn = joint(data)["SN"]
    assert sn["evidence"] == label
    assert sn["agreement_pct"] == (None if k < 2 else 100)
    assert data["coverage"][0]["full_grid_consistent"] == (k == 3)
    assert sn["coverage"] == ("complete" if k == 3 else "partial")


def test_common_records_even_median_and_influence():
    c = cohort({"A": [(-2, 1), (2, 1), (999,)], "B": [(1, 1)] * 8, "C": [(40, 1)]})
    tables = analyze(c)
    rows = joint(tables)
    assert rows["S"]["median"] == 1
    assert rows["S"]["neutral"] == 2
    assert rows["SN"]["status"] == "indeterminate"
    assert any(r["scope"] == "S_only" and r["n"] == 3 for r in tables["sessions"])
    assert any(r["mixed"] and r["median"] == 0 for r in tables["sessions"])
    assert {r["status"] for r in tables["influence"] if r["scope"] == "joint"} == {
        "unchanged",
        "from_neutral",
        "unavailable",
    }
    assert (
        analyze(cohort({"A": [(-9, 2), (1, 2), (2, 2)]}))["influence"][1]["status"]
        == "reversed"
    )


def test_reorder_and_tiny_changes():
    data = {"a": [(1e-19, 4)], "b": [(1, 4)], "c": [(1e6, 4)]}
    result = analyze(cohort(data))
    assert joint(result)["SN"]["status"] == "consistent"
    assert result == analyze(cohort(dict(reversed(list(data.items())))))
    for band in (-1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            analyze(cohort(data), band)


@pytest.fixture(scope="module")
def source(tmp_path_factory):
    root = tmp_path_factory.mktemp("planet-h3")
    result = run_profile(
        planet_fixture(root), None, root, lambda _: None, Event(), profile="planetary"
    )
    return result / "run.json"


def included(path):
    plan = draft([path])
    plan["records"][0].update(date="2026-01-02", review="include", note="fixture")
    return plan


def test_single_session_and_duplicate(source):
    plan = included(source)
    record = plan["records"][0]
    assert not record["errors"]
    record.update(review="pending")
    with pytest.raises(ValueError, match="pending"):
        prepare(plan)
    record.update(review="include")
    assert len(analyze(prepare(plan))["pareto"]) == 6
    plan["records"].append(dict(record))
    data = analyze(prepare(plan))
    assert all("duplicate" in r["reason"] for r in data["exclusions"])
    assert not data["sessions"] and not data["pairs"]


def test_mixed_grid_missing_session_and_mutated_hash(source):
    plan = included(source)
    plan["percentages"] = [25, 100]
    plan["records"].append(
        dict(
            target="jupiter",
            stratum="default",
            review="missing",
            note="missing night",
            event="second",
            date="2026-01-03",
        )
    )
    result = analyze(prepare(plan))
    assert len(result["exclusions"]) == 2 and not result["sessions"]
    assert result["summary"][0]["planned"] == 2
    plan["records"][0]["sha256"] = "changed"
    with pytest.raises(ValueError, match="Source changed"):
        prepare(plan)


@pytest.mark.parametrize(
    "damage", ["units", "reference", "value", "method", "incomplete", "role"]
)
def test_damage(tmp_path, source, damage):
    doc = json.loads(source.read_text())
    row = doc["tables"]["comparisons"][0]
    if damage == "units":
        row["unit"] = "wrong"
    if damage == "value":
        row["value"] += 10
    if damage == "reference":
        row["reference_stack_id"] = "wrong"
    if damage == "method":
        doc["settings"]["metrics"][0]["parameters"]["size_px"] = 123
    if damage == "incomplete":
        doc["status"] = "cancelled"
    if damage == "role":
        doc["recordings"][0]["role"] = "pilot"
    path = tmp_path / "run.json"
    path.write_text(json.dumps(doc))
    if damage in ("method", "incomplete", "role"):
        with pytest.raises(ValueError):
            read_source(path)
    else:
        results = analyze(prepare(included(path)))
        assert results["exclusions"] and not joint(results)["S"]["sessions"]
        assert any(r["scope"] == "N_only" for r in results["sessions"])


def test_lunar_review(tmp_path):
    source = (
        run_profile(
            lunar_fixture(tmp_path, role="main"),
            None,
            tmp_path,
            lambda _: None,
            Event(),
            profile="lunar",
        )
        / "run.json"
    )
    plan = included(source)
    row = plan["records"][0]
    assert "review_alignment" in row["flags"]
    row["note"] = ""
    with pytest.raises(ValueError, match="compatibility"):
        prepare(plan)
    row["note"] = "Mock review"
    result = analyze(prepare(plan))
    assert not result["pareto"]
    assert {r["metric"] for r in result["sessions"]} == {"S", "N", "C3", "C5", "C7"}
    assert all(
        r["unit"] == "pp" for r in result["sessions"] if r["metric"].startswith("C")
    )


def publication(root: Path) -> Path:
    folder = root / "docs" / "old"
    folder.mkdir(parents=True)
    table = folder / "scores.csv"
    rows = [
        dict(
            run_id="x",
            planet="jupiter",
            session="old",
            recording="a",
            percent=p,
            stack=str(p),
            sharpness=200 - p,
            noise=200 - p,
            sharpness_unit="code^2/px^2",
            noise_unit="code",
            centers=120,
            noise_pixels=64,
            status="verified",
            tiff_sha256=f"{p:064x}",
            roi_sha256="b" * 64,
            delta_sharpness=100 - p,
            delta_noise=100 - p,
            pareto=True,
        )
        for p in (5, 10, 25, 50, 75, 100)
    ]
    with table.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    files = {
        "scores.csv": table.read_bytes(),
        "summary.csv": b"run_id,planet\nx,jupiter\n",
        "curves.pdf": b"pdf",
        "curves.png": b"png",
    }
    for k, data in files.items():
        (folder / k).write_bytes(data)

    def sha(v):
        return hashlib.sha256(v).hexdigest()

    published = {k: sha(v) for k, v in files.items()}
    files["start.json"] = json.dumps(
        dict(
            run_id="x",
            config=dict(decision="D74", percentages=[5, 10, 25, 50, 75, 100]),
        )
    ).encode()
    files["complete.json"] = json.dumps(dict(stack_count=6, sha256=published)).encode()
    archive = root / "D74-evidence.zip"
    with ZipFile(archive, "w") as bundle:
        for k, v in files.items():
            bundle.writestr("source/x/" + k, v)
    path = folder / "manifest.json"
    path.write_text(
        json.dumps(
            dict(
                run="x",
                archive=archive.name,
                archive_sha256=sha(archive.read_bytes()),
                published=published,
                sha256={"source/x/" + k: sha(v) for k, v in files.items()},
            )
        )
    )
    return path


def test_d74_and_native_cli(source, tmp_path):
    history = publication(tmp_path)
    before = {p: p.read_bytes() for p in (history, source)}
    draft_result = invoke(tmp_path, "repeatability", "--draft", history, source)
    assert draft_result.returncode == 0, draft_result.stderr
    path = Path(draft_result.stdout.strip())
    plan = load(path)
    for i, r in enumerate(plan["records"]):
        r.update(review="include", date=f"2026-01-0{i + 1}", note="compatible fixture")
    plan["noise_band"] = 1
    path.write_text(json.dumps(plan))
    result = invoke(tmp_path, "repeatability", "--manifest", path)
    assert result.returncode == 0, result.stderr
    directory = Path(result.stdout.strip())
    assert all(p.read_bytes() == v for p, v in before.items())
    data = list(csv.DictReader((directory / "h3_summary.csv").open()))
    assert all(r["sessions"] == "2" and r["evidence"] == "preliminary" for r in data)
    assert (directory / "h3_001.pdf").is_file() and (directory / "h3_001.png").is_file()
    assert json.loads((directory / "sensitivity.json").read_text())["tables"]
    with pytest.raises(ValueError, match="outside"):
        export(plan, history.parent)
    (history.parent / "scores.csv").write_bytes(b"tamper")
    with pytest.raises(ValueError, match="Checksum"):
        prepare(plan)
