"""Independent A24 reference over all stacks, without using membership to select."""

import csv
from io import StringIO
from itertools import product
from math import nextafter
from threading import Event

import pytest
from test_cli import invoke
from test_planetary import planet_fixture

from astronomical_frame_selection.analysis.recommendations import (
    SENSITIVITY,
    Candidates,
    Point,
    Strategy,
    recommend,
)
from astronomical_frame_selection.domain import RecordingId
from astronomical_frame_selection.reporting.recommendations import export, report
from astronomical_frame_selection.runs import read_run, run_profile
from astronomical_frame_selection.storage.history import HistoricalStudy
from astronomical_frame_selection.storage.recommendations import (
    from_history,
    from_snapshot,
)


def group(*points):
    return Candidates("test", RecordingId("jupiter", "night", "one"), "main", points)


def test_exhaustive_independent_reference():
    # 729 ordered triples including identical, dominated and zero-valued outcomes.
    for scores in product(list(product((0, 95, 100), (0, 1, 2))), repeat=3):
        points = []
        for i, (s, n) in enumerate(scores):
            # Check both constrained extrema independently.
            front = s == max(a for a, b in scores if b <= n) and n == min(
                b for a, b in scores if a >= s
            )
            points.append(Point(str(i), str(i + 1), s, n, front))
        smax = max(s for s, n in scores)
        for t in (*SENSITIVITY, 100):
            eligible = [(n, -s) for s, n in scores if 100 * (smax - s) <= t * smax]
            expected = {
                str(i) for i, (s, n) in enumerate(scores) if (n, -s) == min(eligible)
            }
            assert {
                p.stack for p in recommend(group(*points), tolerance=t).winners
            } == expected
            if t in (0, 100):
                rule = Strategy.SHARP if t == 0 else Strategy.QUIET
                assert {
                    p.stack for p in recommend(group(*points), rule).winners
                } == expected


def test_threshold_and_sensitivity():
    points = tuple(
        Point(str(i), str(i), s, 6 - i, True)
        for i, s in enumerate([100, 99, 98, 95, nextafter(95, 0), 90])
    )
    data = group(*points)
    assert recommend(data).winners == (points[3],)
    rows = list(csv.DictReader(StringIO(report([data], Strategy.BALANCED, 5))))
    assert [r["stack_id"] for r in rows if r["status"] == "recommended"] == list(
        "301235"
    )
    assert len(rows) == 36
    assert recommend(data).tradeoff(points[3]) == (5, -3)


@pytest.mark.parametrize("value", [-1, 101, float("nan"), float("inf")])
def test_bad_limit(value):
    with pytest.raises(ValueError):
        recommend(group(), tolerance=value)


def test_exact_ties_and_invalid_front():
    a, b = Point("a", "50", 0, 0, True), Point("b", "100", 0, 0, True)
    result = recommend(group(a, b))
    assert result.winners == (a, b) and result.tradeoff(b) == (None, 0)
    for points in [
        (),
        (a, a),
        (a, Point("x", "100", 0, 1, True)),
        (Point("x", "100", float("nan"), 1, True),),
    ]:
        assert not recommend(group(*points)).winners


def test_sessions_and_exclusions():
    rows = [
        dict(
            run_id="r",
            planet=planet,
            session=session,
            recording="same",
            stack="ref",
            percent="100",
            sharpness="10",
            noise="0",
            pareto="True",
            status="verified",
            sharpness_unit="code^2/px^2",
            noise_unit="code",
            tiff_sha256="a" * 64,
        )
        for planet, session in [("saturn", "a"), ("saturn", "b"), ("moon", "b")]
    ]
    groups = from_history(
        HistoricalStudy(
            {"run": "r"}, {"config": {"percentages": [100]}}, {}, {"scores": rows}
        )
    )
    assert [len(recommend(g).winners) for g in groups] == [1, 1, 0]
    assert "Jupiter" in groups[-1].exclusion


def test_snapshot_integrity_and_cli(tmp_path):
    path = planet_fixture(tmp_path)
    directory = run_profile(
        path, None, tmp_path, lambda e: None, Event(), profile="planetary"
    )
    source = directory / "run.json"
    original = source.read_bytes()
    saved = read_run(directory)
    (g,) = from_snapshot(saved)
    assert recommend(g).winners, g.exclusion
    target = tmp_path / "new.csv"
    proc = invoke(
        tmp_path, "recommend", source, "--strategy", "minimum-noise", "--output", target
    )
    assert proc.returncode == 0, proc.stderr
    assert target.read_bytes() == report([g], Strategy.QUIET, 5).encode()
    assert original == source.read_bytes()
    with pytest.raises(FileExistsError):
        export(target, "test")
    with pytest.raises(ValueError):
        export(directory / "forbidden.csv", "test")
    for section in ("measurements", "comparisons", "pareto"):
        rows = saved["tables"][section]
        last = rows.pop()
        assert not recommend(from_snapshot(saved)[0]).winners
        rows.append(last)
    check = saved["recordings"][0]["verification"][0]
    check["failure"] = {"explanation": "test failure"}
    assert "test failure" in from_snapshot(saved)[0].exclusion
    saved["status"] = "cancelled"
    assert "Incomplete" in from_snapshot(saved)[0].exclusion
