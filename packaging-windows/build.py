"""Build from locked dependencies in a dedicated Windows environment."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import distribution, distributions, version
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path("E:/PracaMagisterska")
NAME = "Astronomical Frame Selection"
VERSION = version("astronomical-frame-selection")


def icon(path: Path) -> None:
    im = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle((4, 4, 251, 251), 55, "#102840")
    for y in (156, 129, 102):
        draw.polygon(
            [(29, y), (118, y - 48), (214, y), (118, y + 49)],
            fill="#0b485b",
            outline="#62dfcf",
            width=7,
        )
    draw.ellipse((77, 59, 158, 140), fill="#f7ad5d")
    draw.polygon(
        [
            (190, 24),
            (196, 47),
            (217, 53),
            (196, 59),
            (190, 82),
            (184, 59),
            (163, 53),
            (184, 47),
        ],
        fill="white",
    )
    im.save(path)


def notices(folder: Path) -> None:
    listing = []
    for dist in distributions():
        name = dist.metadata["Name"]
        listing.append(
            f"{name} {dist.version}  {dist.metadata.get('License-Expression') or dist.metadata.get('License') or 'See package notices'}"
        )
        for file in dist.files or []:
            if file.name.lower().startswith(
                ("license", "copying", "notice")
            ) and ".dist-info" in str(file):
                target = folder / "licenses" / name / file.name
                target.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(dist.locate_file(file), target)
    shutil.copyfile(
        Path(sys.base_prefix) / "LICENSE.txt", folder / "Python-LICENSE.txt"
    )
    (folder / "Dependencies.txt").write_text(
        "Build environment including build-only tools. Qt and PySide libraries are dynamically linked. See https://www.qt.io/licensing/open-source-lgpl-obligations and https://download.qt.io/official_releases/ for corresponding Qt sources.\n\n"
        + "\n".join(sorted(listing)),
        encoding="utf8",
    )


def build() -> None:
    if sys.platform != "win32" or sys.maxsize < 2**32:
        raise RuntimeError("Requires 64-bit Windows Python.")
    work = Path(tempfile.mkdtemp(dir=ROOT / "build", prefix="afs-"))
    dest = ROOT / "releases" / work.name
    dest.mkdir(parents=True)
    icon(work / "afs.ico")
    numbers = tuple(map(int, VERSION.split("."))) + (0,)
    resource = work / "version.txt"
    resource.write_text(
        f"""VSVersionInfo(ffi=FixedFileInfo(filevers={numbers},prodvers={numbers},mask=63,flags=0,OS=262148,fileType=1,subtype=0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[StringStruct('ProductName','{NAME}'),StringStruct('FileDescription','{NAME}'),StringStruct('FileVersion','{VERSION}'),StringStruct('ProductVersion','{VERSION}')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])"""
    )
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--windowed",
        "--noupx",
        "--name",
        NAME,
        "--icon",
        str(work / "afs.ico"),
        "--version-file",
        str(resource),
        "--workpath",
        str(work),
        "--specpath",
        str(work),
        "--distpath",
        str(dest),
        "--hidden-import",
        "matplotlib.backends.backend_qtagg",
        "--hidden-import",
        "matplotlib.backends.backend_svg",
        "--exclude-module",
        "tkinter",
        "--exclude-module",
        "pytest",
    ]
    for package in ("astronomical-frame-selection", "numpy", "tifffile", "matplotlib"):
        dist = distribution(package)
        metadata = next(
            f
            for f in dist.files
            if f.name == "METADATA" and f.parent.name.endswith(".dist-info")
        )
        args.extend(
            ["--add-data", f"{dist.locate_file(metadata)}:{metadata.parent.name}"]
        )
    subprocess.run(
        [*args, str(Path(__file__).with_name("desktop.py").resolve())], check=True
    )
    folder = dest / NAME
    for file in folder.rglob("*"):
        if file.suffix.lower() in (
            ".tif",
            ".tiff",
            ".mov",
            ".ser",
            ".as3",
            ".docx",
        ) or file.name in (
            "direct_url.json",
            "uv_cache.json",
            "run.json",
            "manifest.json",
        ):
            raise RuntimeError(f"Unexpected release content: {file.name}")
    notices(folder)
    (folder / "Start.txt").write_text(
        f"{NAME} {VERSION} · Windows x64\nExtract the full folder to a writable data drive. Keep _internal beside the EXE. Double-click {NAME}.exe. Use Quick Compare for exploration. Choose an external output folder for research. Keep all original inputs separate.\n",
        encoding="utf8",
    )
    (folder / "build.txt").write_text(
        subprocess.check_output(["git", "rev-parse", "HEAD"], text=True)
        + "uv.lock SHA-256 "
        + hashlib.sha256(Path("uv.lock").read_bytes()).hexdigest()
    )
    check = work / "Próba wydania"
    check.mkdir()
    env = os.environ.copy()
    env.update(
        PATH=r"C:\Windows\System32;C:\Windows",
        QT_QPA_PLATFORM="offscreen",
        MPLCONFIGDIR=str(check),
    )
    for k in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(k, None)
    result = subprocess.run(
        [folder / (NAME + ".exe"), "--self-check", check],
        cwd=check,
        env=env,
        timeout=150,
    )
    if result.returncode or not (check / "passed.txt").exists():
        raise RuntimeError(
            (check / "failed.txt").read_text(encoding="utf8")
            if (check / "failed.txt").exists()
            else str(check)
        )
    archive = Path(
        shutil.make_archive(str(dest / f"AFS-{VERSION}-win64"), "zip", dest, NAME)
    )
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n")
    print(archive, digest, check)


if __name__ == "__main__":
    build()
