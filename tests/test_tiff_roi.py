import json
import struct
from pathlib import Path

import numpy as np
import pytest
import tifffile

from astronomical_frame_selection.domain import ImageSize, Region, RegionPurpose
from astronomical_frame_selection.storage.inspection import (
    RecordingInspection,
    inspect_recording_inputs,
)
from astronomical_frame_selection.storage.registry import read_registry, resolve_scope
from astronomical_frame_selection.storage.tiff import (
    StackReadError,
    decode_tiff,
    inspect_tiff,
)


def samples() -> np.ndarray:
    return np.array(
        [
            [[0, 256, 65535], [17, 1000, 30000], [21, 22, 23], [101, 102, 103]],
            [[123, 456, 789], [11, 12, 13], [54, 53, 52], [65530, 7, 8192]],
        ],
        dtype=np.uint16,
    )


@pytest.mark.parametrize(
    ("extension", "separate", "byteorder", "layout"),
    [
        (".tif", False, "<", {"rowsperstrip": 1}),
        (".tiff", True, ">", {"rowsperstrip": 1}),
        (".TIFF", False, ">", {"tile": (16, 16)}),
        (".TIF", True, "<", {"tile": (16, 16)}),
    ],
)
def test_decode_exact_source_samples(
    tmp_path: Path, extension: str, separate: bool, byteorder: str, layout: dict
) -> None:
    path = tmp_path / ("image" + extension)
    expected = samples()
    tifffile.imwrite(
        path,
        np.moveaxis(expected, 2, 0) if separate else expected,
        photometric="rgb",
        planarconfig="separate" if separate else "contig",
        byteorder=byteorder,
        **layout,
    )
    before = path.read_bytes()
    size = inspect_tiff(path).size
    assert size == ImageSize(4, 2)
    actual = decode_tiff(path)
    assert actual.shape == (2, 4, 3) and actual.dtype == np.uint16
    np.testing.assert_array_equal(actual, expected)
    edge = Region("edge", RegionPurpose.DETAIL, 2, 0, 2, 2)
    np.testing.assert_array_equal(
        actual[edge.slices(size)],
        [[[21, 22, 23], [101, 102, 103]], [[54, 53, 52], [65530, 7, 8192]]],
    )
    region = Region("corner", RegionPurpose.ON_OBJECT_NOISE, 3, 1, 1, 1)
    np.testing.assert_array_equal(actual[region.slices(size)], [[[65530, 7, 8192]]])
    with pytest.raises(ValueError):
        actual[0, 0, 0] = 100
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "profile",
    ["gray", "rgba", "8bit", "signed", "compressed", "multipage", "extension"],
)
def test_unsupported_profile(tmp_path: Path, profile: str) -> None:
    path = tmp_path / ("stack.bin" if profile == "extension" else "stack.tif")
    data = samples()
    if profile == "gray":
        tifffile.imwrite(path, data[:, :, 0], photometric="minisblack")
    elif profile == "multipage":
        with tifffile.TiffWriter(path) as writer:
            for _ in range(2):
                writer.write(data, photometric="rgb")
    else:
        if profile == "rgba":
            data = np.concatenate((data, data[:, :, :1]), axis=2)
        if profile in ("8bit", "signed"):
            data = data.astype("uint8" if profile == "8bit" else "int16")
        tifffile.imwrite(
            path,
            data,
            photometric="rgb",
            compression="deflate" if profile == "compressed" else None,
        )
    for read in (inspect_tiff, decode_tiff):
        with pytest.raises(StackReadError) as error:
            read(path)
        assert error.value.reason.code == "unsupported_profile"


def test_truncated_last_strip_fails_only_on_decode(tmp_path: Path) -> None:
    path = tmp_path / "short.tif"
    tifffile.imwrite(path, samples(), photometric="rgb", rowsperstrip=1)
    path.write_bytes(path.read_bytes()[:-2])
    assert inspect_tiff(path).size == ImageSize(4, 2)
    with pytest.raises(StackReadError) as error:
        decode_tiff(path)
    assert error.value.reason.code == "pixel_decode_error"


def test_missing_strip_is_not_filled_with_zero(tmp_path: Path) -> None:
    path = tmp_path / "sparse.tif"
    tifffile.imwrite(path, samples(), photometric="rgb", rowsperstrip=1)
    with tifffile.TiffFile(path, mode="r+") as tif:
        page = tif.pages[0]
        page.tags["StripOffsets"].overwrite((page.dataoffsets[0], 0))
        page.tags["StripByteCounts"].overwrite((page.databytecounts[0], 0))
    with pytest.raises(StackReadError) as error:
        decode_tiff(path)
    assert error.value.reason.code == "pixel_decode_error"


@pytest.mark.parametrize(("bigtiff", "byteorder"), [(False, "<"), (True, ">")])
@pytest.mark.parametrize("target", ["header", "directory", "tag_value"])
def test_segment_overlapping_metadata(
    tmp_path: Path, bigtiff: bool, byteorder: str, target: str
) -> None:
    path = tmp_path / "overlap.tif"
    tifffile.imwrite(
        path,
        samples(),
        photometric="rgb",
        bigtiff=bigtiff,
        byteorder=byteorder,
        description="A" * 100,
        metadata=None,
    )
    with tifffile.TiffFile(path, mode="r+") as tif:
        page = tif.pages[0]
        offset = {
            "header": 1,
            "directory": page.offset + 2,
            "tag_value": page.tags["ImageDescription"].valueoffset + 1,
        }[target]
        page.tags["StripOffsets"].overwrite((offset,))
    with pytest.raises(StackReadError) as error:
        decode_tiff(path)
    assert error.value.reason.code == "pixel_decode_error"


def test_single_directory_with_two_logical_images(tmp_path: Path) -> None:
    path = tmp_path / "volume.tiff"
    tifffile.imwrite(
        path, np.stack([samples(), samples()]), photometric="rgb", truncate=True
    )
    with tifffile.TiffFile(path) as tif:
        assert len(tif.pages) == 1 and tif.series[0].shape == (2, 2, 4, 3)
    for read in (inspect_tiff, decode_tiff):
        with pytest.raises(StackReadError) as error:
            read(path)
        assert error.value.reason.code == "unsupported_profile"


@pytest.mark.parametrize("target", ["directory", "external_value"])
def test_segment_overlapping_linked_metadata_directory(
    tmp_path: Path, target: str
) -> None:
    path = tmp_path / "linked-metadata.tif"
    # A private tag of TIFF type IFD links to a one-entry metadata directory.
    tifffile.imwrite(
        path,
        samples(),
        photometric="rgb",
        byteorder="<",
        extratags=[(65000, 13, 1, 0, False)],
    )
    start = path.stat().st_size
    value_offset = start + 2 + 12 + 4
    with path.open("ab") as stream:
        stream.write(struct.pack("<HHHIII", 1, 270, 2, 80, value_offset, 0))
        stream.write(b"x" * 79 + b"\0")
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags[65000].overwrite(start)
        tif.pages[0].tags["StripOffsets"].overwrite(
            start if target == "directory" else value_offset
        )
    with pytest.raises(StackReadError) as error:
        decode_tiff(path)
    assert error.value.reason.code == "pixel_decode_error"


def test_pixels_can_precede_image_directory(tmp_path: Path) -> None:
    path = tmp_path / "late-directory.tif"
    tifffile.imwrite(path, samples(), photometric="rgb", byteorder="<")
    with tifffile.TiffFile(path) as tif:
        start = tif.pages[0].offset
        end = tif.pages.next_page_offset + 4
    raw = path.read_bytes()
    with path.open("r+b") as stream:
        stream.seek(4)
        stream.write(struct.pack("<I", len(raw)))
        stream.seek(0, 2)
        stream.write(raw[start:end])
    np.testing.assert_array_equal(decode_tiff(path), samples())


@pytest.mark.parametrize(("bigtiff", "byteorder"), [(False, ">"), (True, "<")])
def test_dangling_directory_pointer(
    tmp_path: Path, bigtiff: bool, byteorder: str
) -> None:
    path = tmp_path / "broken-chain.tif"
    tifffile.imwrite(
        path, samples(), photometric="rgb", bigtiff=bigtiff, byteorder=byteorder
    )
    with tifffile.TiffFile(path) as tif:
        pointer = tif.pages.next_page_offset
    with path.open("r+b") as stream:
        stream.seek(pointer)
        stream.write(
            struct.pack(
                byteorder + ("Q" if bigtiff else "I"), path.stat().st_size + 100
            )
        )
    for read in (inspect_tiff, decode_tiff):
        with pytest.raises(StackReadError) as error:
            read(path)
        assert error.value.reason.code == "unreadable_tiff"


@pytest.fixture
def recording(tmp_path: Path) -> dict:
    for name in ("quarter", "ref"):
        tifffile.imwrite(tmp_path / f"{name}.tif", samples(), photometric="rgb")
    return {
        "recording_id": "r",
        "dataset_role": "main",
        "stacks": [
            {"stack_id": name, "retained_percent": pct, "path": f"{name}.tif"}
            for name, pct in (("quarter", 25), ("ref", 100))
        ],
        "roi": {
            "basis_stack_id": "ref",
            "source_width": 4,
            "source_height": 2,
            "regions": [
                {
                    "region_id": "edge",
                    "purpose": "detail",
                    "x": 3,
                    "y": 1,
                    "width": 1,
                    "height": 1,
                }
            ],
            "verification": {"status": "pending", "reviewed_stack_ids": []},
        },
    }


def inspect(tmp_path: Path, rec: dict) -> RecordingInspection:
    path = tmp_path / "study.json"
    doc = {
        "format_version": 1,
        "study_settings": {"expected_percentages": {"main": [25, 100]}},
        "objects": [
            {
                "object_id": "moon",
                "sessions": [{"session_id": "s", "recordings": [rec]}],
            }
        ],
    }
    path.write_text(json.dumps(doc), encoding="utf-8")
    registry = read_registry(path)
    (recording,) = resolve_scope(registry, recording="r")
    return inspect_recording_inputs(registry, recording)


def codes(result: RecordingInspection) -> set[str]:
    return {f.reason.code for f in result.findings}


def save_review(tmp_path: Path, rec: dict) -> None:
    inspection = inspect(tmp_path, rec)
    assert inspection.review_scope_sha256 and not inspection.verified
    rec["roi"]["verification"] = {
        "status": "verified",
        "reviewed_stack_ids": [h.stack.id.stack_id for h in inspection.headers],
        "scope_sha256": inspection.review_scope_sha256,
    }
    assert inspect(tmp_path, rec).verified


def test_header_only_review_roundtrip(
    tmp_path: Path, recording: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_decode(*args, **kwargs):
        pytest.fail("header inspection decoded pixels")

    monkeypatch.setattr(tifffile.TiffPage, "asarray", unexpected_decode)
    assert codes(inspect(tmp_path, recording)) == {"unverified_roi"}
    save_review(tmp_path, recording)
    recording["stacks"].reverse()
    recording["stacks"][0]["retained_percent"] = 100.0
    assert codes(inspect(tmp_path, recording)) == set()


@pytest.mark.parametrize("keep_reference_entry", [False, True])
def test_incomplete_review_requires_identifiable_basis(
    tmp_path: Path, recording: dict, keep_reference_entry: bool
) -> None:
    save_review(tmp_path, recording)
    if keep_reference_entry:
        (tmp_path / "ref.tif").unlink()
    else:
        recording["stacks"].pop()
        recording["roi"]["basis_stack_id"] = "never-registered"
    result = inspect(tmp_path, recording)
    assert "roi_basis_unavailable" in codes(result)
    assert result.review_scope_sha256 is None and not result.verified
    recording["roi"]["basis_stack_id"] = "quarter"
    save_review(tmp_path, recording)


def test_restored_file_at_same_registered_path_requires_review(
    tmp_path: Path, recording: dict
) -> None:
    recording["roi"]["basis_stack_id"] = "quarter"
    reference = tmp_path / "ref.tif"
    original = reference.read_bytes()
    reference.unlink()
    save_review(tmp_path, recording)
    assert codes(inspect(tmp_path, recording)) == {"missing_file"}
    reference.write_bytes(original)
    restored = inspect(tmp_path, recording)
    assert not restored.verified and codes(restored) == {"unverified_roi"}


def test_mixed_sample_format_error_is_local(tmp_path: Path, recording: dict) -> None:
    path = tmp_path / "quarter.tif"
    tifffile.imwrite(path, samples().astype("int16"), photometric="rgb")
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags["SampleFormat"].overwrite((1, 2, 1))
    result = inspect(tmp_path, recording)
    assert codes(result) & {"unsupported_profile", "unreadable_tiff"}
    assert [h.stack.id.stack_id for h in result.headers] == ["ref"]


def test_damaged_pixels_leave_other_stack_decodable(
    tmp_path: Path, recording: dict
) -> None:
    damaged = tmp_path / "quarter.tif"
    damaged.write_bytes(damaged.read_bytes()[:-1])
    result = inspect(tmp_path, recording)
    quarter, reference = result.headers
    with pytest.raises(StackReadError) as error:
        decode_tiff(quarter.stack.path)
    assert error.value.reason.code == "pixel_decode_error"
    np.testing.assert_array_equal(decode_tiff(reference.stack.path), samples())


@pytest.mark.parametrize(
    "change",
    [
        "rectangle",
        "purpose",
        "basis",
        "contents",
        "path",
        "remove",
        "restore",
        "claimed_ids",
        "status",
    ],
)
def test_review_scope_changes(tmp_path: Path, recording: dict, change: str) -> None:
    stacks = recording["stacks"]
    roi = recording["roi"]
    if change == "restore":
        reference = stacks.pop()
        roi["basis_stack_id"] = "quarter"
    save_review(tmp_path, recording)
    if change == "rectangle":
        roi["regions"][0]["x"] = 2
    elif change == "purpose":
        roi["regions"][0]["purpose"] = "background_noise"
    elif change == "basis":
        roi["basis_stack_id"] = "quarter"
    elif change == "contents":
        changed = samples()
        changed[0, 0, 0] = 777
        tifffile.imwrite(tmp_path / "quarter.tif", changed, photometric="rgb")
    elif change == "path":
        (tmp_path / "copy.tif").write_bytes((tmp_path / "quarter.tif").read_bytes())
        stacks[0]["path"] = "copy.tif"
    elif change == "remove":
        stacks.pop(0)
    elif change == "restore":
        stacks.append(reference)
    elif change == "claimed_ids":
        roi["verification"]["reviewed_stack_ids"] = ["ref", "ref"]
    else:
        roi["verification"]["status"] = "pending"
    result = inspect(tmp_path, recording)
    assert not result.verified and "unverified_roi" in codes(result)


def test_geometry_and_local_header_failures(tmp_path: Path, recording: dict) -> None:
    path = tmp_path / "quarter.tif"
    tifffile.imwrite(path, samples()[:, :2], photometric="rgb")
    assert decode_tiff(path).shape == (2, 2, 3)
    result = inspect(tmp_path, recording)
    assert codes(result) == {
        "incompatible_geometry",
        "roi_out_of_bounds",
        "unverified_roi",
    }
    for f in result.findings:
        if f.reason.code != "unverified_roi":
            assert f.subject.stack_id == "quarter"
    assert result.review_scope_sha256 is None
    path.write_bytes(b"not a tiff")
    result = inspect(tmp_path, recording)
    assert "unreadable_tiff" in codes(result)
    assert [h.stack.id.stack_id for h in result.headers] == ["ref"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("x", -1),
        ("y", -1),
        ("x", 4),
        ("y", 2),
        ("width", 0),
        ("height", -1),
        ("x", True),
        ("width", 1.0),
        ("purpose", "invalid"),
    ],
)
def test_invalid_saved_rectangle(
    tmp_path: Path, recording: dict, field: str, value: object
) -> None:
    recording["roi"]["regions"][0][field] = value
    result = inspect(tmp_path, recording)
    assert "invalid_roi" in codes(result) and result.review_scope_sha256 is None
    assert len(result.headers) == 2


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ("absent", "missing_roi"),
        ("mismatched_size", "roi_size_mismatch"),
        ("bad_size", "invalid_roi"),
        ("duplicate_id", "invalid_roi"),
        ("unknown_basis", "roi_basis_unavailable"),
        ("conflict", "duplicate_variant"),
    ],
)
def test_unusable_selections(
    tmp_path: Path, recording: dict, change: str, code: str
) -> None:
    roi = recording["roi"]
    if change == "absent":
        del recording["roi"]
    elif change == "mismatched_size":
        roi["source_width"] = 5
    elif change == "bad_size":
        roi["source_height"] = 0
    elif change == "duplicate_id":
        roi["regions"].append(roi["regions"][0].copy())
    elif change == "conflict":
        recording["stacks"][0]["retained_percent"] = 100
    else:
        roi["basis_stack_id"] = "absent"
    result = inspect(tmp_path, recording)
    assert (
        code in codes(result)
        and not result.verified
        and result.review_scope_sha256 is None
    )
