import subprocess
import sys
from pathlib import Path


def test_installed_domain_imports_outside_checkout_without_gui(tmp_path: Path) -> None:
    script = """
import sys
from importlib.metadata import version

def reject_gui(event, args):
    if event == "import" and args[0].split(".")[0] in {
        "PySide6", "PyQt6", "PyQt5", "tkinter"
    }:
        raise AssertionError(f"Domain attempted a GUI import: {args[0]}")

sys.addaudithook(reject_gui)
from astronomical_frame_selection.domain import RecordingId
assert version("astronomical-frame-selection")
assert RecordingId("moon", "s", "r").recording_id == "r"
"""
    subprocess.run([sys.executable, "-I", "-c", script], cwd=tmp_path, check=True)
