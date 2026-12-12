"""Exercise the installed console script against generated TIFFs."""

import hashlib
import json
import os
import signal
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

import pytest
import tifffile
from test_workflow import registry_fixture

from astronomical_frame_selection import cli
from astronomical_frame_selection.runs import read_run


def invoke(cwd: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
    launcher = Path(sys.executable).with_name("afs.exe" if os.name == "nt" else "afs")
    return subprocess.run(
        [launcher, *args], cwd=cwd, capture_output=True, encoding="utf-8", timeout=60
    )


@pytest.mark.parametrize(
    "args",
    [
        ("validate", "--all"),
        ("analyze", "--registry", "study.json"),
        ("validate", "--registry", "study.json", "--all", "--recording", "first"),
        ("analyze", "--registry", "study.json", "--recording", "one", "two"),
        (
            "analyze",
            "--registry",
            "study.json",
            "--recording",
            "one",
            "--recording",
            "two",
        ),
        ("validate", "--registry", "study.json", "--all", "--output-root", "out"),
    ],
)
def test_usage(tmp_path, args):
    result = invoke(tmp_path, *args)
    assert result.returncode == 2 and "usage:" in result.stderr and not result.stdout
    assert not list(tmp_path.iterdir())


def test_validation_only(tmp_path):
    path = registry_fixture(tmp_path)
    cwd = tmp_path / "other"
    cwd.mkdir()
    result = invoke(cwd, "validate", "--registry", path, "--all")
    assert result.returncode == 0, result.stderr
    assert "recordings=4" in result.stdout
    assert "moon/s/first [main] headers=2/2 roi_verified=True" in result.stdout
    assert "missing_variant" in result.stderr
    assert "pixel_decode_error" not in result.stderr
    assert not list(cwd.iterdir())
    assert not (tmp_path / "results").exists()


@pytest.mark.parametrize("command", ["validate", "analyze"])
def test_ambiguous_recording(tmp_path, command):
    path = registry_fixture(tmp_path)
    doc = json.loads(path.read_text())
    sessions = doc["objects"][0]["sessions"]
    sessions.append(dict(sessions[0], session_id="other"))
    path.write_text(json.dumps(doc))
    result = invoke(tmp_path, command, "--registry", path, "--recording", "first")
    assert result.returncode == 2 and not result.stdout
    assert "ambiguous recording" in result.stderr and "other" in result.stderr
    assert "inspect_stack" not in result.stderr
    scoped = invoke(
        tmp_path, command, "--registry", path, "--recording", "moon", "s", "first"
    )
    assert scoped.returncode == 0, scoped.stderr
    if command == "validate":
        assert "recordings=1" in scoped.stdout
    else:
        directory = Path(scoped.stdout.strip())
        assert directory.parent == tmp_path / "results"
        run = read_run(directory)
        assert run["status"] == "complete"
        assert len(run["recordings"]) == 1
        assert run["recordings"][0]["recording"]["session_id"] == "s"
        assert not run["recordings"][0]["findings"]
        assert [row["value"] for row in run["tables"]["comparisons"]] == [
            -399,
            -399,
            0,
            0,
        ]


def test_batch_with_local_failures(tmp_path):
    path = registry_fixture(tmp_path)
    cwd = tmp_path / "other"
    cwd.mkdir()
    result = invoke(
        cwd, "analyze", "--registry", path, "--all", "--output-root", "my runs"
    )
    assert result.returncode == 0, result.stderr
    assert len(result.stdout.splitlines()) == 1
    directory = Path(result.stdout.strip())
    assert directory.parent == cwd / "my runs"
    assert all(
        word in result.stderr
        for word in (
            "inspect_stack",
            "metric",
            "aggregate",
            "export",
            "complete",
            "missing_variant",
            "pixel_decode_error",
        )
    )
    run = read_run(directory)
    assert run["status"] == "complete" and len(run["recordings"]) == 4
    assert run["settings"]["pareto"] is None
    assert run["tables"]["pareto"] == []
    assert run["tables"]["measurements"][0]["value"] == 300
    assert run["tables"]["comparisons"][0]["reason"] == "reference_unavailable"
    assert run["tables"]["sessions"][0]["count"] == 2
    assert run["tables"]["sessions"][0]["value"] == {"numerator": 1, "denominator": 2}
    assert (directory / "measurements.csv").is_file()
    assert (directory / "figure-0001.pdf").is_file()


def test_operational_errors(tmp_path):
    path = registry_fixture(tmp_path)
    invalid = invoke(tmp_path, "validate", "--registry", "missing.json", "--all")
    assert (
        invalid.returncode == 1
        and "missing.json" in invalid.stderr
        and not invalid.stdout
    )
    result = invoke(
        tmp_path, "analyze", "--registry", path, "--all", "--output-root", path
    )
    assert result.returncode == 1 and not result.stdout and path.name in result.stderr
    assert json.loads(path.read_text())["format_version"] == 1


def test_long_output_root(tmp_path):
    path = registry_fixture(tmp_path)
    root = tmp_path / ("long" * 25) / ("path" * 25)
    result = invoke(
        tmp_path,
        "analyze",
        "--registry",
        path,
        "--recording",
        "first",
        "--output-root",
        root,
    )
    assert result.returncode == 0, result.stderr
    directory = Path(result.stdout.strip())
    assert directory.parent == root
    assert read_run(directory)["status"] == "complete"


def test_changed_review_keeps_whole_stack_diagnostic(tmp_path):
    path = registry_fixture(tmp_path)
    image = tmp_path / "first-25.tif"
    pixels = tifffile.imread(image)
    pixels[0, 0, 0] = 509
    tifffile.imwrite(image, pixels, photometric="rgb")
    result = invoke(tmp_path, "analyze", "--registry", path, "--recording", "first")
    assert result.returncode == 0, result.stderr
    assert "unverified_roi" in result.stderr
    data = read_run(Path(result.stdout.strip()))
    whole, detail = data["tables"]["measurements"][:2]
    assert whole["value"] == 502 and whole["unit"] == "ADU"
    assert detail["value"] is None and detail["reason"] == "unverified_roi"


@pytest.mark.parametrize("stage", ["metric", "export"])
def test_sigint_saves_partial_run(tmp_path, monkeypatch, capsys, stage):
    # Deliver a real SIGINT synchronously at a known checkpoint, including on Windows.
    path = registry_fixture(tmp_path)
    previous = signal.getsignal(signal.SIGINT)
    progress = cli._progress

    def interrupt(event):
        progress(event)
        if event.stage == stage and event.completed == 1:
            signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(cli, "_progress", interrupt)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "afs",
            "analyze",
            "--registry",
            str(path),
            "--recording",
            "first",
            "--output-root",
            str(tmp_path),
        ],
    )
    (entry,) = distribution("astronomical-frame-selection").entry_points.select(
        group="console_scripts", name="afs"
    )
    assert entry.load()() == 130
    assert signal.getsignal(signal.SIGINT) == previous
    out, err = capsys.readouterr()
    assert "cancelled" in err and len(out.splitlines()) == 1
    saved = read_run(Path(out.strip()))
    assert saved["status"] == "cancelled" and saved["stopped_at"]["stage"] == stage
    assert saved["tables"]["measurements"]
    assert saved["batch_summarized"] == (stage == "export")
    assert ("measurements.csv" in saved["artifacts"]) == (stage == "export")


def test_validate_sigint(tmp_path, monkeypatch, capsys):
    from astronomical_frame_selection.storage import inspection

    path = registry_fixture(tmp_path)
    original = inspection.inspect_tiff
    opened = []

    def interrupted(image, **kwargs):
        opened.append(image)
        signal.raise_signal(signal.SIGINT)
        return original(image, **kwargs)

    monkeypatch.setattr(inspection, "inspect_tiff", interrupted)
    monkeypatch.chdir(tmp_path)
    assert (
        cli.main(["validate", "--registry", str(path), "--recording", "first"]) == 130
    )
    assert opened == [tmp_path / "first-25.tif"]
    assert "cancelled" in capsys.readouterr().err
    assert not (tmp_path / "results").exists()


@pytest.mark.parametrize("command", ["validate", "analyze"])
def test_review_unicode_pipes(tmp_path, monkeypatch, command):
    path = registry_fixture(tmp_path)
    doc = json.loads(path.read_text())
    name = "Łódź-★"
    doc["objects"][0]["sessions"][0]["recordings"][0]["recording_id"] = name
    path.write_text(json.dumps(doc))
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")
    output = tmp_path / "wyniki-Łódź"
    options = ["--output-root", output] if command == "analyze" else []
    result = invoke(
        tmp_path, command, "--registry", path, "--recording", name, *options
    )
    assert result.returncode == 0, result.stderr
    assert name in result.stderr
    if command == "validate":
        assert name in result.stdout
    else:
        directory = Path(result.stdout.strip())
        assert directory.parent == output
        assert read_run(directory)["status"] == "complete"


@pytest.mark.parametrize("command", ["validate", "analyze"])
def test_review_hyphen_selector(tmp_path, command):
    path = registry_fixture(tmp_path)
    doc = json.loads(path.read_text())
    sessions = doc["objects"][0]["sessions"]
    sessions[0]["recordings"][2]["recording_id"] = "-east"
    sessions.append(dict(sessions[0], session_id="other"))
    path.write_text(json.dumps(doc))
    result = invoke(
        tmp_path, command, "--registry", path, "--recording", "moon", "s", "-east"
    )
    assert result.returncode == 0, result.stderr
    if command == "validate":
        assert "moon/s/-east" in result.stdout and "recordings=1" in result.stdout
    else:
        assert read_run(Path(result.stdout.strip()))["settings"]["selected"] == [
            dict(object_id="moon", session_id="s", recording_id="-east")
        ]


def test_review_literal_option_ids(tmp_path):
    path = registry_fixture(tmp_path)
    doc = json.loads(path.read_text())
    obj = doc["objects"][0]
    obj["object_id"] = "--all"
    session = obj["sessions"][0]
    session["session_id"] = "--help"
    session["recordings"][0]["recording_id"] = "--recording"
    path.write_text(json.dumps(doc))
    result = invoke(
        tmp_path,
        "validate",
        "--registry",
        path,
        "--recording",
        "--",
        "--all",
        "--help",
        "--recording",
    )
    assert result.returncode == 0, result.stderr
    assert (
        "--all/--help/--recording" in result.stdout and "recordings=1" in result.stdout
    )


@pytest.mark.parametrize("deep_registry", [False, True])
def test_review_long_inputs(tmp_path, deep_registry):
    path = registry_fixture(tmp_path)
    base = tmp_path / ("inputs" * 20) / ("session" * 18)
    # Construct the fixture independently of the application's path helper.
    access = Path("\\\\?\\" + str(base)) if os.name == "nt" else base
    access.mkdir(parents=True)
    try:
        doc = json.loads(path.read_text())
        record = doc["objects"][0]["sessions"][0]["recordings"][2]
        for stack in record["stacks"]:
            name = stack["path"]
            (access / name).write_bytes((tmp_path / name).read_bytes())
            if not deep_registry:
                stack["path"] = str(base / name)
        registry = base / path.name if deep_registry else path
        target = access / path.name if deep_registry else path
        target.write_text(json.dumps(doc))
        args = ["--registry", registry, "--recording", "first"]
        check = invoke(tmp_path, "validate", *args)
        assert check.returncode == 0 and "headers=2/2" in check.stdout, check.stderr
        result = invoke(tmp_path, "analyze", *args)
        assert result.returncode == 0, result.stderr
        saved = read_run(Path(result.stdout.strip()))
        assert saved["settings"]["registry"]["path"] == str(registry)
        assert saved["tables"]["measurements"][0]["value"] == 501
        header = saved["recordings"][0]["inspection"]["headers"][0]
        assert (
            header["header"]["sha256"]
            == hashlib.sha256((tmp_path / "first-25.tif").read_bytes()).hexdigest()
        )
        assert header["stack"]["path"] == str(base / "first-25.tif")
        if deep_registry:
            assert saved["tables"]["comparisons"][1]["value"] == -399
    finally:
        for name in ("first-25.tif", "first-100.tif", path.name):
            (access / name).unlink(missing_ok=True)
        access.rmdir()
        access.parent.rmdir()
