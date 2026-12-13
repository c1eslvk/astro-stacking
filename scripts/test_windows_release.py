"""Exercise the repository release tool independently of the packaged test suite."""

import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import build_windows_release as release
import pytest


@pytest.fixture
def payload(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    files = {
        "pyproject.toml": b'[project]\nname="example"\nversion="1"',
        "uv.lock": b"locked",
        "src/example.py": b"example",
    }

    def git(command: str, *args: str) -> bytes:
        if command == "rev-parse":
            return b"a" * 40
        if command == "ls-tree":
            return b"".join(
                f"100644 blob {i}\t{name}\0".encode() for i, name in enumerate(files)
            )
        assert command == "cat-file"
        return list(files.values())[int(args[-1])]

    monkeypatch.setattr(release, "git", git)
    return files


@pytest.mark.parametrize("failure", ["interrupt", "corrupt", "omit"])
def test_failure_then_retry(
    tmp_path: Path,
    payload: dict[str, bytes],
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    original = ZipFile.writestr
    calls = 0

    def write(package, info, data):
        nonlocal calls
        calls += 1
        if calls == 4:
            if failure == "interrupt":
                raise OSError("interrupted write")
            if failure == "omit":
                return
            data += b"changed"
        original(package, info, data)

    with monkeypatch.context() as patch:
        patch.setattr(ZipFile, "writestr", write)
        with pytest.raises(OSError):
            release.build("HEAD", tmp_path)
    assert calls >= 4
    assert not list(tmp_path.iterdir())
    archive = release.build("HEAD", tmp_path)
    assert list(tmp_path.iterdir()) == [archive]
    with ZipFile(archive) as package:
        manifest = json.loads(package.read(f"{archive.stem}/RELEASE.json"))
        for name, data in payload.items():
            assert package.read(f"{archive.stem}/{name}") == data
            assert manifest["files"][name] == sha256(data).hexdigest()


def test_competing_publication(
    tmp_path: Path, payload: dict[str, bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "example-1-aaaaaaa-windows-source.zip"
    original = ZipFile.writestr

    def write(package, info, data):
        if not package.namelist():
            with destination.open("xb") as stream:
                stream.write(b"other build")
        original(package, info, data)

    monkeypatch.setattr(ZipFile, "writestr", write)
    with pytest.raises(FileExistsError):
        release.build("HEAD", tmp_path)
    assert list(tmp_path.iterdir()) == [destination]
    assert destination.read_bytes() == b"other build"


def test_existing_release(tmp_path: Path, payload: dict[str, bytes]) -> None:
    archive = release.build("HEAD", tmp_path)
    before = archive.read_bytes()
    payload["uv.lock"] = b"different"
    with pytest.raises(FileExistsError):
        release.build("HEAD", tmp_path)
    assert list(tmp_path.iterdir()) == [archive]
    assert archive.read_bytes() == before
