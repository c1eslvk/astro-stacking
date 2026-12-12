"""Filesystem paths for local I/O, separate from registered identities."""

import os
from pathlib import Path


def io_path(source: Path) -> Path:
    """Use extended Windows paths for long inputs and leave room for export suffixes."""
    if os.name != "nt":
        return source
    path = os.path.abspath(source)
    if len(path.encode("utf-16-le")) < 2 * 230 or path.startswith(
        ("\\\\?\\", "\\\\.\\")
    ):
        return Path(path)
    if path.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + path[2:])
    return Path("\\\\?\\" + path)
