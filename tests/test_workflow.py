import json
import weakref
from dataclasses import replace
from pathlib import Path
from threading import Event

import numpy as np
import pytest
import tifffile

from astronomical_frame_selection import workflow
from astronomical_frame_selection.analysis.comparisons import (
    ParetoInputs,
    compare_recording,
)
from astronomical_frame_selection.analysis.metrics import (
    ConfigurationError,
    MetricCatalog,
    MetricDefinition,
)
from astronomical_frame_selection.domain import (
    AnalysisPurpose,
    Measurement,
    RegionPurpose,
)
from astronomical_frame_selection.storage import inspection
from astronomical_frame_selection.storage.inspection import inspect_recording_inputs
from astronomical_frame_selection.storage.registry import read_registry, resolve_scope
from astronomical_frame_selection.workflow import analyze


def registry_fixture(
    root: Path, *, reference_first: bool = False, include_noise: bool = True
) -> Path:
    rows = []
    for name, reference, tested in (
        ("absent", None, 300),
        ("damaged", 700, 500),
        ("first", 900, 501),
        ("second", 101, 501),
    ):
        stacks = []
        for percent, value in ((25, tested), (100, reference)):
            if value is None:
                continue
            path = root / f"{name}-{percent}.tif"
            pixels = np.full((2, 4, 3), [value, 600, 65535], dtype=np.uint16)
            tifffile.imwrite(path, pixels, photometric="rgb")
            if name == "damaged" and percent == 100:
                path.write_bytes(path.read_bytes()[:-1])
            stacks.append(
                {
                    "stack_id": str(percent),
                    "retained_percent": percent,
                    "path": path.name,
                }
            )
        rows.append(
            {
                "recording_id": name,
                "dataset_role": "main",
                "stacks": stacks[::-1] if reference_first else stacks,
                "roi": {
                    "basis_stack_id": "25" if reference is None else "100",
                    "source_width": 4,
                    "source_height": 2,
                    "regions": [
                        {
                            "region_id": "detail",
                            "purpose": "detail",
                            "x": 1,
                            "y": 0,
                            "width": 2,
                            "height": 1,
                        }
                    ],
                },
            }
        )
        if include_noise:
            rows[-1]["roi"]["regions"].append(
                {
                    "region_id": "noise",
                    "purpose": "on_object_noise",
                    "x": 0,
                    "y": 1,
                    "width": 1,
                    "height": 1,
                }
            )
    doc = {
        "format_version": 1,
        "study_settings": {"expected_percentages": {"main": [25, 100]}},
        "objects": [
            {"object_id": "moon", "sessions": [{"session_id": "s", "recordings": rows}]}
        ],
    }
    path = root / "experiment.json"
    path.write_text(json.dumps(doc))
    registry = read_registry(path)
    for row, rec in zip(
        rows, resolve_scope(registry, all_recordings=True), strict=True
    ):
        check = inspect_recording_inputs(registry, rec)
        row["roi"]["verification"] = {
            "status": "verified",
            "scope_sha256": check.review_scope_sha256,
            "reviewed_stack_ids": [h.stack.id.stack_id for h in check.headers],
        }
    path.write_text(json.dumps(doc))
    return path


def catalog() -> MetricCatalog:
    def channel(pixels, region, params):
        return pixels[0, 0, params["channel"]]

    return MetricCatalog(
        MetricDefinition(
            key, outcome, "ADU", purpose, channel, {"channel": index}, lambda p: None
        )
        for key, outcome, purpose, index in (
            ("a", "detail_sharpness", RegionPurpose.DETAIL, 0),
            ("b", "on_object_noise", RegionPurpose.ON_OBJECT_NOISE, 1),
            ("whole", "whole_sample", None, 1),
            ("contrast", "local_contrast", RegionPurpose.DETAIL, 0),
            ("wrong_region", "on_object_noise", RegionPurpose.BACKGROUND_NOISE, 1),
            ("optional", "background_noise", RegionPurpose.BACKGROUND_NOISE, 2),
        )
    )


KEYS = {"a": {}, "b": {}, "optional": {}}
PARETO = ParetoInputs("a", "b")


@pytest.mark.parametrize("reference_first", [False, True])
def test_same_recording_reference_and_local_failures(tmp_path, reference_first):
    path = registry_fixture(tmp_path, reference_first=reference_first)
    run = analyze(path, catalog(), KEYS, pareto=PARETO)
    assert run.stopped_at is None
    absent, damaged, first, second = run.recordings
    assert [r.recording.recording_id for r in run.recordings] == [
        "absent",
        "damaged",
        "first",
        "second",
    ]
    for result, absolute, code in (
        (absent, 300, "missing_variant"),
        (damaged, 500, "pixel_decode_error"),
    ):
        assert code in {f.reason.code for f in result.findings}
        assert result.measurements[0].outcome == absolute
        assert result.comparisons[0].difference.code == "reference_unavailable"
        assert [e.eligible for e in result.eligibility] == [True, False, False]
    assert absent.comparisons[0].reference is None
    assert damaged.comparisons[0].reference.stack_id == "100"
    for result, expected in ((first, -399), (second, 400)):
        changes = {
            c.tested.metric_id: c
            for c in result.comparisons
            if c.tested.retained_percent == 25
        }
        assert changes["a"].difference == expected
        assert changes["a"].reference.recording == result.recording
        assert changes["a"].tested.roi_id == "detail"
        assert changes["b"].difference == 0
        assert changes["optional"].difference.code == "missing_roi"
        assert all(e.eligible for e in result.eligibility)
    assert analyze(
        path, catalog(), KEYS, recordings="first", pareto=PARETO
    ).recordings == (first,)


def test_decode_once_release_and_snapshot(tmp_path, monkeypatch):
    path = registry_fixture(tmp_path)
    overrides = {"a": {"channel": 0}, "b": {}}
    selections = ["second", "first"]
    refs = []
    decoded = []
    original = workflow.decode_tiff

    def track(path, **kwargs):
        assert all(ref() is None for ref in refs)
        pixels = original(path, **kwargs)
        decoded.append(path.name)
        refs.append(weakref.ref(pixels))
        return pixels

    monkeypatch.setattr(workflow, "decode_tiff", track)

    def mutate(event):
        if event.stage == "inspect":
            overrides["a"]["channel"] = 2
            selections.clear()
            path.write_text("{}")

    run = analyze(path, catalog(), overrides, recordings=selections, progress=mutate)
    assert decoded == [
        "first-25.tif",
        "first-100.tif",
        "second-25.tif",
        "second-100.tif",
    ]
    assert all(ref() is None for ref in refs)
    assert run.settings.metrics[0].parameters == {"channel": 0}
    assert [r.measurements[0].outcome for r in run.recordings] == [501, 501]


@pytest.mark.parametrize(
    ("stage", "count"), [("inspect", 0), ("stack", 0), ("metric", 1), ("compare", 6)]
)
def test_cancel_preserves_completed_work(tmp_path, stage, count):
    path = registry_fixture(tmp_path)
    flag = Event()

    def stop(event):
        if (
            event.recording.recording_id == "second"
            and event.stage == stage
            and (stage != "metric" or event.metric_id == "b")
        ):
            flag.set()

    run = analyze(
        path,
        catalog(),
        KEYS,
        recordings=["first", "second"],
        pareto=PARETO,
        progress=stop,
        cancel=flag,
    )
    assert run.stopped_at.stage == stage
    assert run.stopped_at.recording.recording_id == "second"
    assert all(e.eligible for e in run.recordings[0].eligibility)
    assert len(run.recordings[0].comparisons) == 6
    if stage == "inspect":
        assert len(run.recordings) == 1
    else:
        partial = run.recordings[1]
        assert len(partial.measurements) == count
        if stage == "metric":
            assert partial.measurements[0].outcome == 501
        assert partial.findings == partial.comparisons == partial.eligibility == ()


def test_unexpected_error_propagates(tmp_path):
    path = registry_fixture(tmp_path)

    def broken(*args):
        raise RuntimeError("implementation defect")

    metrics = MetricCatalog(
        [MetricDefinition("broken", "test", "ADU", None, broken, {}, lambda p: None)]
    )
    with pytest.raises(RuntimeError, match="implementation defect") as error:
        analyze(path, metrics, {"broken": {}})
    assert error.traceback[-1].name == "broken"


def test_invalid_pareto_configuration_stops_before_inspection(tmp_path):
    path = registry_fixture(tmp_path)
    with pytest.raises(ConfigurationError):
        analyze(
            path,
            catalog(),
            KEYS,
            pareto=ParetoInputs("a", "missing"),
            progress=lambda e: pytest.fail("work started"),
        )


def test_changed_reviewed_file_and_unverified_roi(tmp_path):
    path = registry_fixture(tmp_path)

    def replace(event):
        if event.stage == "stack" and event.stack.stack_id == "100":
            tifffile.imwrite(
                tmp_path / "first-100.tif",
                np.zeros((2, 4, 3), dtype="uint16"),
                photometric="rgb",
            )

    (result,) = analyze(
        path, catalog(), {"a": {}, "whole": {}}, recordings="first", progress=replace
    ).recordings
    assert "source_changed" in {f.reason.code for f in result.findings}
    (result,) = analyze(
        path, catalog(), {"a": {}, "whole": {}}, recordings="first"
    ).recordings
    assert result.measurements[0].outcome.code == "unverified_roi"
    assert result.measurements[1].outcome == 600
    assert result.comparisons[1].difference.code == "unverified_roi"


def test_missing_required_metric_only_excludes_front(tmp_path):
    path = registry_fixture(tmp_path, include_noise=False)
    (result,) = analyze(
        path, catalog(), KEYS, recordings="first", pareto=PARETO
    ).recordings
    eligibility = {e.purpose: e for e in result.eligibility}
    assert eligibility[AnalysisPurpose.MAIN_PAIRED_COMPARISON].eligible
    assert {
        f.reason.code for f in eligibility[AnalysisPurpose.FULL_PARETO_FRONT].exclusions
    } == {"pareto_value_unavailable"}


@pytest.mark.parametrize(
    "pair",
    [
        ParetoInputs("b", "a"),
        ParetoInputs("a", "a"),
        ParetoInputs("contrast", "b"),
        ParetoInputs("a", "optional"),
        ParetoInputs("a", "wrong_region"),
    ],
)
def test_review_pareto_role_before_inspection(tmp_path, pair):
    path = registry_fixture(tmp_path)
    events = []
    with pytest.raises(ConfigurationError):
        analyze(
            path,
            catalog(),
            KEYS | {"contrast": {}, "wrong_region": {}},
            recordings="first",
            pareto=pair,
            progress=events.append,
        )
    assert events == []


@pytest.fixture
def comparison_inputs(tmp_path):
    registry = read_registry(registry_fixture(tmp_path))
    (rec,) = resolve_scope(registry, recording="first")
    tested, reference = (
        Measurement(
            stack=s.id,
            retained_percent=s.retained_percent,
            metric_id="m",
            unit="ADU",
            roi_id="detail",
            outcome=0,
        )
        for s in rec.stacks
    )
    return rec, tested, reference


@pytest.mark.parametrize(
    ("tested_value", "reference_value", "expected"),
    [
        (2**53 + 1, float(2**53), 1),
        (float(2**53), 2**53 + 1, -1),
        (10**400, 0.0, 10**400),
        (0.25, 1, -0.75),
        (2**53 + 1, -0.5, 9007199254740994.0),
    ],
)
def test_review_mixed_precision(
    comparison_inputs, tested_value, reference_value, expected
):
    rec, tested, reference = comparison_inputs
    change, baseline = compare_recording(
        rec,
        (
            replace(tested, outcome=tested_value),
            replace(reference, outcome=reference_value),
        ),
        True,
    )
    assert change.difference == expected
    assert baseline.difference == 0


@pytest.mark.parametrize("foreign_index", [0, 1])
def test_review_foreign_recording(comparison_inputs, foreign_index):
    rec, tested, reference = comparison_inputs
    rows = [tested, reference]
    row = rows[foreign_index]
    rows[foreign_index] = replace(
        row, stack=replace(row.stack, recording=replace(rec.id, session_id="other"))
    )
    with pytest.raises(ValueError, match="recording"):
        compare_recording(rec, tuple(rows), True)


def test_review_cancel_between_header_reads(tmp_path, monkeypatch):
    path = registry_fixture(tmp_path)
    flag = Event()
    opened = []
    inspect = inspection.inspect_tiff

    def track(path, **kwargs):
        header = inspect(path, **kwargs)
        opened.append(path.name)
        if path.name == "second-25.tif":
            flag.set()
        return header

    monkeypatch.setattr(inspection, "inspect_tiff", track)
    run = analyze(path, catalog(), KEYS, recordings=["first", "second"], cancel=flag)
    assert opened == ["first-25.tif", "first-100.tif", "second-25.tif"]
    assert run.stopped_at.stage == "inspect_stack"
    assert run.stopped_at.stack.stack_id == "100"
    assert (run.stopped_at.completed, run.stopped_at.total) == (1, 2)
    assert len(run.recordings) == 1
    assert run.recordings[0].comparisons[0].difference == -399


@pytest.mark.parametrize("roi", [None, {}])
def test_review_auxiliary_replacement(tmp_path, roi):
    path = registry_fixture(tmp_path)
    doc = json.loads(path.read_text())
    row = doc["objects"][0]["sessions"][0]["recordings"][2]
    if roi is None:
        del row["roi"]
    else:
        row["roi"] = roi
    path.write_text(json.dumps(doc))

    def substitute(event):
        if event.stage == "stack" and event.stack.stack_id == "25":
            tifffile.imwrite(
                tmp_path / "first-25.tif",
                np.zeros((2, 4, 3), dtype="uint16"),
                photometric="rgb",
            )

    (result,) = analyze(
        path, catalog(), {"whole": {}}, recordings="first", progress=substitute
    ).recordings
    assert [(m.stack.stack_id, m.outcome) for m in result.measurements] == [
        ("100", 600)
    ]
    assert any(
        f.reason.code == "source_changed" and f.subject.stack_id == "25"
        for f in result.findings
    )


@pytest.mark.parametrize(
    ("tested_value", "reference_value"), [(10**400, 0.5), (1e308, -1e308)]
)
def test_unrepresentable_difference_retains_absolute_values(
    comparison_inputs, tested_value, reference_value
):
    rec, tested, reference = comparison_inputs
    change, baseline = compare_recording(
        rec,
        (
            replace(tested, outcome=tested_value),
            replace(reference, outcome=reference_value),
        ),
        True,
    )
    assert change.difference.code == "non_finite_difference"
    assert change.tested.outcome == tested_value
    assert baseline.tested.outcome == reference_value
    assert baseline.difference == 0


def test_workflow_summary_uses_only_complete_eligible_recordings(tmp_path):
    run = analyze(registry_fixture(tmp_path), catalog(), KEYS, pareto=PARETO)
    (obj,) = run.objects
    (session,) = obj.sessions
    assert [x.recording_id for x in session.recordings] == [
        "absent",
        "damaged",
        "first",
        "second",
    ]
    sharp, _, optional = session.medians[:3]
    assert sharp.median == 0.5
    assert [r.recording_id for r in sharp.contributors] == ["first", "second"]
    assert optional.recording_count == 0
    assert all(r.denominator == 2 and r.numerator == 1 for r in session.recurrence)
    assert [e.recording.recording_id for e in session.front_exclusions] == [
        "absent",
        "damaged",
    ]
    assert run.recordings[0].measurements[0].outcome == 300
    assert run.recordings[0].membership == ()


def test_cancel_before_aggregation_retains_recording_fronts(tmp_path):
    flag = Event()

    def cancel(event):
        if event.stage == "aggregate":
            flag.set()

    run = analyze(
        registry_fixture(tmp_path),
        catalog(),
        KEYS,
        pareto=PARETO,
        recordings=["first", "second"],
        progress=cancel,
        cancel=flag,
    )
    assert run.stopped_at.stage == "aggregate"
    assert run.objects is None
    assert [[point.on_front for point in r.membership] for r in run.recordings] == [
        [False, True],
        [True, False],
    ]
