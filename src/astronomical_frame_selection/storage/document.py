"""Atomic edits of a validated registry without rewriting unrelated numeric tokens."""

import hashlib
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..domain import Registry
from .paths import io_path
from .registry import read_registry


def patch_json(
    text: str,
    path: list[str | int],
    payload: dict | None = None,
    *,
    append: str | None = None,
) -> str:
    """Walk known valid JSON by key or array index. Avoid rounding decimal tokens."""
    decoder = json.JSONDecoder()
    token = re.compile(r"[^\s,:]")
    start = token.search(text).start()
    for key in path:
        pos = token.search(text, start + 1).start()
        index = 0
        while text[pos] not in "]}":
            field = index
            if text[start] == "{":
                field, pos = decoder.raw_decode(text, pos)
                pos = token.search(text, pos).start()
            if key == field:
                start = pos
                break
            _, end = decoder.raw_decode(text, pos)
            pos = token.search(text, end).start()
            index += 1
        else:
            if key not in (
                "roi",
                "metadata",
                "project_notes",
                "selected_frame_count",
                "missing_reason",
            ):
                raise ValueError("Recording no longer present")
            return (
                text[:pos].rstrip() + f', "{key}": ' + json.dumps(payload) + text[pos:]
            )
    _, end = decoder.raw_decode(text, start)
    if append is not None:
        if text[start] != "[":
            raise ValueError("Expected a registry array")
        separator = ", " if text[start + 1 : end - 1].strip() else ""
        return text[: end - 1] + separator + append + text[end - 1 :]
    return text[:start] + json.dumps(payload) + text[end:]


def update_registry(
    registry: Registry,
    location: list[str | int],
    payload: dict | None = None,
    *,
    append: str | None = None,
) -> Registry:
    path = io_path(registry.path)
    if path.is_symlink():
        raise ValueError("Open the registry directly before saving through a link.")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != registry.sha256:
        raise ValueError("Registry changed on disk. Reopen it before saving.")
    updated = patch_json(content.decode("utf-8"), location, payload, append=append)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_bytes(updated.encode("utf-8"))
        read_registry(temporary)
        if path.read_bytes() != content:
            raise ValueError("Registry changed during save. Reopen it before saving.")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return read_registry(registry.path)
