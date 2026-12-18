"""Input integrity in the shared validation, analysis and saved-run paths."""

import hashlib
import json
from pathlib import Path
from threading import Event

import pytest
from test_cli import invoke
from test_workflow import KEYS, PARETO, catalog, registry_fixture

from astronomical_frame_selection.runs import read_run
from astronomical_frame_selection.storage.inspection import RecordingInspection
from astronomical_frame_selection.workflow import analyze, validate


@pytest.fixture
def study(tmp_path: Path) -> Path:
    path = registry_fixture(tmp_path)
    doc = json.loads(path.read_text())
    rows = doc["objects"][0]["sessions"][0]["recordings"]
    del rows[:2]
    path.write_text(json.dumps(doc))
    return path


def inspections(path: Path, selector: str | None = None) -> list[RecordingInspection]:
    return [check for _, check in validate(path, selector, Event(), lambda _: None)]


def test_identical_copies_are_advisory_and_scoped(study: Path) -> None:
    first, second = inspections(study)
    assert not first.warnings
    (warning,) = second.warnings
    assert warning.code == "duplicate_content"
    assert "moon/s/first/25" in warning.explanation
    assert "moon/s/second/25" in warning.explanation
    assert not inspections(study, "second")[0].warnings
    run = analyze(study, catalog(), KEYS, pareto=PARETO)
    assert run.recordings[1].inspection.warnings == (warning,)
    assert all(e.eligible for r in run.recordings for e in r.eligibility)


@pytest.mark.parametrize("linked", [False, True])
def test_shared_physical_source_without_roi(study: Path, linked: bool) -> None:
    doc = json.loads(study.read_text())
    session = doc["objects"][0]["sessions"][0]
    first, second = session["recordings"]
    del first["roi"], second["roi"]
    second["recording_id"] = first["recording_id"]
    session["recordings"] = [first]
    doc["objects"][0]["sessions"].append(
        {"session_id": "other", "recordings": [second]}
    )
    shared = first["stacks"][0]["path"]
    if linked:
        alias = study.parent / "linked.tif"
        try:
            alias.hardlink_to(study.parent / shared)
        except PermissionError:
            pytest.skip("temporary filesystem permissions prevent hard-link creation")
        shared = alias.name
    second["stacks"][0]["path"] = shared
    second["stacks"][0]["metadata"] = {"tiff_sha256": "0" * 64}
    study.write_text(json.dumps(doc))
    _, check = inspections(study)
    (warning,) = check.warnings
    assert warning.code == "shared_recording_source"
    assert "moon/s/first/25" in warning.explanation
    assert "moon/other/first/25" in warning.explanation
    assert {f.reason.code for f in check.findings} == {
        "missing_roi",
        "tiff_sha256_mismatch",
    }


def test_copies_in_one_recording_without_metadata(study: Path) -> None:
    src = study.parent / "first-25.tif"
    (study.parent / "first-100.tif").write_bytes(src.read_bytes())
    doc = json.loads(study.read_text())
    del doc["objects"][0]["sessions"][0]["recordings"][0]["roi"]
    study.write_text(json.dumps(doc))
    (check,) = inspections(study, "first")
    assert [w.code for w in check.warnings] == ["duplicate_content"]
    assert {f.reason.code for f in check.findings} == {"missing_roi"}


@pytest.mark.parametrize(
    "declared", [None, "valid", "g" * 64, 42, "", "0" * 63, "0" * 64]
)
def test_declared_hash_and_local_failure(study: Path, declared: object) -> None:
    doc = json.loads(study.read_text())
    reference = doc["objects"][0]["sessions"][0]["recordings"][0]["stacks"][1]
    actual = hashlib.sha256((study.parent / reference["path"]).read_bytes()).hexdigest()
    valid = declared in (None, "valid")
    reference["metadata"] = {
        "tiff_sha256": actual.upper() if declared == "valid" else declared
    }
    study.write_text(json.dumps(doc))
    original = study.read_bytes()
    check, other = inspections(study)
    assert other.verified
    first, second = analyze(study, catalog(), KEYS, pareto=PARETO).recordings
    assert first.inspection == check
    assert all(d.eligible for d in second.eligibility)
    assert study.read_bytes() == original
    if valid:
        assert check.verified and not check.findings
        assert all(d.eligible for d in first.eligibility)
        return
    code = "tiff_sha256_mismatch" if declared == "0" * 64 else "invalid_tiff_sha256"
    (issue,) = [f for f in check.findings if f.reason.code == code]
    assert issue.subject.stack_id == "100"
    assert "first-100.tif" in issue.reason.explanation
    assert not check.verified and not first.membership
    assert first.measurements and all(
        m.retained_percent == 25 for m in first.measurements
    )
    assert all(c.difference.code == "reference_unavailable" for c in first.comparisons)


def test_cli_reports_and_saves_integrity_checks(study: Path) -> None:
    doc = json.loads(study.read_text())
    ref = doc["objects"][0]["sessions"][0]["recordings"][0]["stacks"][1]
    ref["metadata"] = {"tiff_sha256": "f" * 64}
    study.write_text(json.dumps(doc))
    for command in ("validate", "analyze"):
        result = invoke(study.parent, command, "--registry", study, "--all")
        assert result.returncode == 0, result.stderr
        assert "warning duplicate_content" in result.stderr
        assert "tiff_sha256_mismatch" in result.stderr
    directory = Path(result.stdout.strip())
    saved = read_run(directory)
    assert saved["diagnostics"]["warnings"] == 1
    assert (
        saved["recordings"][1]["inspection"]["warnings"][0]["code"]
        == "duplicate_content"
    )
    assert "duplicate_content" in (directory / "run.log").read_text(encoding="utf-8")
    assert saved["tables"]["sessions"][0]["count"] == 1
