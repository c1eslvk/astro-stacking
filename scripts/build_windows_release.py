"""Package committed application files and the current Windows installation guide."""

import argparse
import hashlib
import json
import os
import subprocess
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
INPUTS = (".python-version", "pyproject.toml", "uv.lock", "src", "tests")


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def build(revision: str, output: Path) -> Path:
    commit = (
        git("rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
        .decode()
        .strip()
    )
    entries = git("ls-tree", "-r", "-z", commit, "--", *INPUTS)
    files: dict[str, bytes] = {}
    for entry in entries.rstrip(b"\0").split(b"\0"):
        metadata, raw_name = entry.split(b"\t", 1)
        mode, kind, oid = metadata.split()
        name = raw_name.decode()
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError(f"Unexpected release entry {name}")
        files[name] = git("cat-file", "blob", oid.decode())
    files["INSTALL.md"] = (
        (ROOT / "docs/WINDOWS_INSTALL.md").read_text(encoding="utf-8").encode()
    )
    project = tomllib.loads(files["pyproject.toml"].decode())["project"]
    version = project["version"]
    prefix = f"{project['name']}-{version}-{commit[:7]}-windows-source"
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    manifest = dict(
        version=version,
        source_commit=commit,
        lock_sha256=hashes["uv.lock"],
        files=hashes,
    )
    files["RELEASE.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"{prefix}.zip"
    with TemporaryDirectory(dir=output, prefix=".build-") as staging:
        candidate = Path(staging) / "release.tmp"
        # Stable ordering and timestamps make the ZIP independent of checkout mtimes.
        with ZipFile(candidate, "x") as package:
            for name, data in sorted(files.items()):
                info = ZipInfo(f"{prefix}/{name}")
                info.create_system = 0
                info.external_attr = 0x20
                package.writestr(info, data)

        # Reopen the closed ZIP and compare every byte, including the manifest.
        with ZipFile(candidate) as package:
            if package.namelist() != [f"{prefix}/{name}" for name in sorted(files)]:
                raise OSError("Unexpected release archive members")
            for name, data in files.items():
                if package.read(f"{prefix}/{name}") != data:
                    raise OSError(f"Release content mismatch: {name}")

        # Neither operation replaces a destination created by a concurrent build.
        if os.name == "nt":
            candidate.rename(archive)
        else:
            archive.hardlink_to(candidate)
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", help="Git revision of the application to package")
    parser.add_argument("--output", type=Path, default=ROOT / "results/releases")
    args = parser.parse_args()
    archive = build(args.revision, args.output)
    print(archive)
    print(hashlib.sha256(archive.read_bytes()).hexdigest())
