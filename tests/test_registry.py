import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest

from astronomical_frame_selection.domain import DatasetRole, RecordingId
from astronomical_frame_selection.storage.registry import (
    RegistryError,
    inspect_recording,
    read_registry,
    resolve_scope,
)


def registry_document() -> dict:
    return {
        "format_version": 1,
        "study_settings": {
            "expected_percentages": {"pilot": [5, 10, 25, 50, 75, 100], "main": [100]}
        },
        "objects": [
            {
                "object_id": "moon",
                "sessions": [
                    {
                        "session_id": "s1",
                        "recordings": [
                            {
                                "recording_id": "r1",
                                "dataset_role": "main",
                                "stacks": [
                                    {
                                        "stack_id": "ref",
                                        "retained_percent": 100,
                                        "path": "images/ref.tif",
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ],
    }


def write_registry(path: Path, document: dict) -> Path:
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    return path


def test_minimal_registry_from_another_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    document = registry_document()
    session = document["objects"][0]["sessions"][0]
    session["metadata"] = {"notes": "Księżyc"}
    recording = session["recordings"][0]
    recording["metadata"] = {
        "pipp_settings": {"crop": False},
        "original_frame_count": None,
        "missing_reasons": {"original_frame_count": "log unavailable"},
    }
    recording["roi"] = {"verification": {"status": "pending"}}
    stack = recording["stacks"][0]
    stack.update(selected_frame_count=None, missing_reason="no stacking log")
    source = tmp_path / stack["path"]
    source.parent.mkdir()
    source.write_bytes(b"presence-only fixture")
    path = write_registry(tmp_path / "study.json", document)
    original = path.read_bytes()
    monkeypatch.chdir(source.parent)
    registry = read_registry(Path("../study.json"))
    (result,) = resolve_scope(registry, recording="r1")
    assert result.id == RecordingId("moon", "s1", "r1")
    assert result.role is DatasetRole.MAIN
    assert registry.objects[0].sessions[0].metadata["notes"] == "Księżyc"
    assert result.metadata["pipp_settings"] == {"crop": False}
    assert result.metadata["original_frame_count"] is None
    assert result.metadata["iso"] is None
    assert result.metadata["missing_reasons"] == {
        "original_frame_count": "log unavailable"
    }
    assert result.roi == recording["roi"]
    (actual,) = result.stacks
    assert actual.id.recording == result.id
    assert actual.source_path == "images/ref.tif"
    assert actual.path.samefile(source)
    assert actual.selected_frame_count is None
    assert actual.missing_reason == "no stacking log"
    assert inspect_recording(registry, result) == ()
    assert path.read_bytes() == original
    assert source.read_bytes() == b"presence-only fixture"


def test_role_settings_and_conflicting_sources(tmp_path: Path) -> None:
    doc = registry_document()
    records = doc["objects"][0]["sessions"][0]["recordings"]
    pilot = deepcopy(records[0])
    pilot.update(recording_id="pilot-1", dataset_role="pilot")
    records.append(pilot)
    ref = tmp_path / "main-reference.tif"
    ref.touch()
    records[0]["stacks"][0].update(path=str(ref), selected_frame_count=12)
    pilot["stacks"] = [
        {"stack_id": "a", "path": "a.tif", "retained_percent": 25},
        {"stack_id": "b", "path": "b.tif", "retained_percent": 25.0},
        {"stack_id": "c", "path": "c.tif", "retained_percent": 80},
    ]
    (tmp_path / "a.tif").touch()
    registry = read_registry(write_registry(tmp_path / "registry.json", doc))
    main_record, pilot_record = resolve_scope(registry, all_recordings=True)
    assert main_record.stacks[0].selected_frame_count == 12
    assert inspect_recording(registry, main_record) == ()
    findings = inspect_recording(registry, pilot_record)
    assert all(f.recording == pilot_record.id for f in findings)
    assert [
        f.retained_percent for f in findings if f.reason.code == "missing_variant"
    ] == [5, 10, 50, 75, 100]
    (conflict,) = [f for f in findings if f.reason.code == "duplicate_variant"]
    assert conflict.retained_percent == 25
    assert [(s.id.stack_id, s.source_path) for s in conflict.sources] == [
        ("a", "a.tif"),
        ("b", "b.tif"),
    ]
    assert [
        f.sources[0].source_path for f in findings if f.reason.code == "missing_file"
    ] == ["b.tif", "c.tif"]
    assert [
        f.retained_percent for f in findings if f.reason.code == "unexpected_variant"
    ] == [80]


def test_repeated_stack_id_keeps_both_paths(tmp_path: Path) -> None:
    doc = registry_document()
    stacks = doc["objects"][0]["sessions"][0]["recordings"][0]["stacks"]
    stacks.append(dict(stacks[0], path="another.tif"))
    registry = read_registry(write_registry(tmp_path / "registry.json", doc))
    (rec,) = resolve_scope(registry, recording="r1")
    findings = inspect_recording(registry, rec)
    for code in ("duplicate_variant", "duplicate_stack_id"):
        (finding,) = [f for f in findings if f.reason.code == code]
        assert [s.source_path for s in finding.sources] == [
            "images/ref.tif",
            "another.tif",
        ]


def test_selectors_diagnose_ambiguity_and_preserve_order(tmp_path: Path) -> None:
    doc = registry_document()
    sessions = doc["objects"][0]["sessions"]
    sessions.append(dict(sessions[0], session_id="s2"))
    registry = read_registry(write_registry(tmp_path / "registry.json", doc))
    with pytest.raises(RegistryError, match="ambiguous") as error:
        resolve_scope(registry, recording="r1")
    assert all(s in str(error.value) for s in ("s1", "s2"))
    with pytest.raises(RegistryError, match="unknown"):
        resolve_scope(registry, recording="missing")
    with pytest.raises(RegistryError, match="either"):
        resolve_scope(registry)
    with pytest.raises(RegistryError, match="either"):
        resolve_scope(registry, recording="r1", all_recordings=True)
    full = resolve_scope(registry, all_recordings=True)
    assert [r.id.session_id for r in full] == ["s1", "s2"]
    assert resolve_scope(registry, recording=RecordingId("moon", "s2", "r1")) == (
        full[1],
    )


@pytest.mark.parametrize(
    "second_path", ["ref.tif", "images/../ref.tif", "linked.tif", "other.tif"]
)
def test_shared_source_paths(tmp_path: Path, second_path: str) -> None:
    doc = registry_document()
    doc["study_settings"]["expected_percentages"]["main"] = [25, 100]
    stacks = doc["objects"][0]["sessions"][0]["recordings"][0]["stacks"]
    stacks[0]["path"] = "ref.tif"
    stacks.append({"stack_id": "quarter", "path": second_path, "retained_percent": 25})
    (tmp_path / "images").mkdir()
    reference = tmp_path / "ref.tif"
    reference.touch()
    if second_path == "linked.tif":
        try:
            (tmp_path / second_path).hardlink_to(reference)
        except PermissionError:
            pytest.skip("temporary filesystem permissions prevent hard-link creation")
    if second_path == "other.tif":
        (tmp_path / second_path).touch()
    registry = read_registry(write_registry(tmp_path / "registry.json", doc))
    (rec,) = resolve_scope(registry, all_recordings=True)
    findings = inspect_recording(registry, rec)
    if second_path == "other.tif":
        assert findings == ()
    else:
        (conflict,) = findings
        assert conflict.reason.code == "shared_source"
        assert conflict.recording == rec.id
        assert [
            (s.id.stack_id, s.retained_percent, s.source_path) for s in conflict.sources
        ] == [("ref", 100, "ref.tif"), ("quarter", 25, second_path)]


@pytest.mark.parametrize(
    "field",
    [
        "original_frame_count",
        "pipp_input_count",
        "pipp_output_count",
        "eligible_frame_pool",
    ],
)
@pytest.mark.parametrize("value", [-1, False, "unknown", 1.0, 0, 12, None])
def test_recording_frame_counts(tmp_path: Path, field: str, value: object) -> None:
    doc = registry_document()
    doc["objects"][0]["sessions"][0]["recordings"][0]["metadata"] = {field: value}
    path = write_registry(tmp_path / "registry.json", doc)
    if value is None or (type(value) is int and value >= 0):
        (rec,) = resolve_scope(read_registry(path), all_recordings=True)
        assert rec.metadata[field] == value
    else:
        with pytest.raises(
            RegistryError,
            match=rf"metadata\.{field}: expected a nonnegative integer or null",
        ):
            read_registry(path)


@pytest.mark.parametrize("location", ["actual", "expected"])
def test_percentage_above_reference_is_rejected(tmp_path: Path, location: str) -> None:
    doc = registry_document()
    if location == "actual":
        doc["objects"][0]["sessions"][0]["recordings"][0]["stacks"][0][
            "retained_percent"
        ] = "TOKEN"
    else:
        doc["study_settings"]["expected_percentages"]["main"] = ["TOKEN", 100]
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(doc).replace('"TOKEN"', "100.000000000000001"), encoding="utf-8"
    )
    with pytest.raises(RegistryError, match=r"percentage in"):
        read_registry(path)


def test_exact_percentage_matching(tmp_path: Path) -> None:
    doc = registry_document()
    doc["study_settings"]["expected_percentages"]["main"] = ["NEAR", "TINY", 100]
    stacks = doc["objects"][0]["sessions"][0]["recordings"][0]["stacks"]
    stacks[0].update(retained_percent="NEAR", path="near.tif")
    (tmp_path / "near.tif").touch()
    path = tmp_path / "registry.json"
    near = "99.999999999999999"
    raw = json.dumps(doc).replace('"NEAR"', near).replace('"TINY"', "1e-400")
    path.write_text(raw, encoding="utf-8")
    registry = read_registry(path)
    (rec,) = resolve_scope(registry, all_recordings=True)
    assert rec.stacks[0].retained_percent == Decimal(near)
    assert [
        (f.reason.code, f.retained_percent) for f in inspect_recording(registry, rec)
    ] == [("missing_variant", Decimal("1e-400")), ("missing_variant", 100)]


@pytest.mark.parametrize(
    ("token", "diagnostic"),
    [
        ("99.999999999999999", "including 100"),
        ("-1e-400", "percentage in"),
        ("0.000", "percentage in"),
        ("1e-999999999999999999999", "unsupported JSON number"),
    ],
)
def test_invalid_exact_reference_configuration(
    tmp_path: Path, token: str, diagnostic: str
) -> None:
    doc = registry_document()
    doc["study_settings"]["expected_percentages"]["main"] = ["TOKEN"]
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(doc).replace('"TOKEN"', token), encoding="utf-8")
    with pytest.raises(RegistryError, match=diagnostic):
        read_registry(path)


@pytest.mark.parametrize(
    ("data", "diagnostic"),
    [
        (b"{", "line 1"),
        (b"[]", "expected an object"),
        (b"\xff", "utf-8"),
        (b'{"metadata":{"x":1,"x":2}}', "duplicate JSON field 'x'"),
        (b'{"x":NaN}', "non-finite"),
        (b'{"x":1e999}', "non-finite"),
        (b'{"format_version":true}', "format_version"),
        (b'{"format_version":2}', "format_version"),
    ],
)
def test_bad_input_reports_source_and_diagnostic(
    tmp_path: Path, data: bytes, diagnostic: str
) -> None:
    path = tmp_path / "invalid.json"
    path.write_bytes(data)
    with pytest.raises(RegistryError) as error:
        read_registry(path)
    assert str(path) in str(error.value)
    assert diagnostic in str(error.value)


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ({"pilot": [5, 100]}, "no expected percentages for main"),
        ({"main": [25]}, "including 100"),
        ({"main": [100, 100]}, "distinct"),
        ({"main": [True, 100]}, "percentage"),
        ({"main": [0, 100]}, "percentage"),
        ({"other": [100]}, "pilot"),
        ({}, "at least one role"),
    ],
)
def test_invalid_role_settings(tmp_path: Path, config: dict, message: str) -> None:
    doc = registry_document()
    doc["study_settings"]["expected_percentages"] = config
    with pytest.raises(RegistryError, match=message):
        read_registry(write_registry(tmp_path / "registry.json", doc))


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"selected_frame_count": True}, "selected_frame_count"),
        ({"retained_percent": 101}, "retained_percent"),
        ({"selected_frame_count": 1, "missing_reason": "absent"}, "missing_reason"),
        ({"path": None}, "path"),
        ({"stack_id": ""}, "stack_id"),
        ({"selected_frames": 2}, "unknown fields"),
    ],
)
def test_bad_stack_field_reports_location(
    tmp_path: Path, fields: dict, message: str
) -> None:
    doc = registry_document()
    doc["objects"][0]["sessions"][0]["recordings"][0]["stacks"][0].update(fields)
    with pytest.raises(RegistryError, match=message) as error:
        read_registry(write_registry(tmp_path / "registry.json", doc))
    assert "$.objects[0].sessions[0].recordings[0].stacks[0]" in str(error.value)


def test_duplicate_sibling_recording_id(tmp_path: Path) -> None:
    doc = registry_document()
    recordings = doc["objects"][0]["sessions"][0]["recordings"]
    recordings.append(deepcopy(recordings[0]))
    with pytest.raises(RegistryError, match="duplicate ID 'r1'"):
        read_registry(write_registry(tmp_path / "registry.json", doc))


def test_missing_reason_requires_missing_metadata(tmp_path: Path) -> None:
    doc = registry_document()
    recording = doc["objects"][0]["sessions"][0]["recordings"][0]
    recording["metadata"] = {"iso": 800, "missing_reasons": {"iso": "unknown"}}
    with pytest.raises(RegistryError, match="missing_reasons.iso"):
        read_registry(write_registry(tmp_path / "registry.json", doc))


def test_missing_registry_reports_its_path(tmp_path: Path) -> None:
    path = tmp_path / "absent.json"
    with pytest.raises(RegistryError) as error:
        read_registry(path)
    assert str(path) in str(error.value)


def test_missing_stacks_collection_is_malformed_but_empty_set_is_inspectable(
    tmp_path: Path,
) -> None:
    doc = registry_document()
    recording = doc["objects"][0]["sessions"][0]["recordings"][0]
    del recording["stacks"]
    path = tmp_path / "registry.json"
    with pytest.raises(RegistryError, match="stacks: expected an array"):
        read_registry(write_registry(path, doc))
    recording["stacks"] = []
    registry = read_registry(write_registry(path, doc))
    (rec,) = resolve_scope(registry, recording="r1")
    (finding,) = inspect_recording(registry, rec)
    assert (finding.reason.code, finding.retained_percent, finding.sources) == (
        "missing_variant",
        100,
        (),
    )
