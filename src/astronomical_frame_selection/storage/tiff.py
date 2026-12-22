"""Read source samples in stored raster order, without display transformations."""

import hashlib
import struct
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from math import prod
from pathlib import Path
from typing import BinaryIO

import numpy as np
import tifffile
from numpy.typing import NDArray

from ..domain import ImageSize, Reason
from .paths import io_path


class StackReadError(ValueError):
    """A local stack error that the caller can attach to its stack identity."""

    def __init__(self, path: Path, code: str, message: str) -> None:
        self.reason = Reason(code, f"{path}: {message}")
        super().__init__(self.reason.explanation)


@dataclass(frozen=True)
class TiffHeader:
    size: ImageSize
    sha256: str | None


def _directory_end(stream: BinaryIO, layout: tifffile.TiffFormat, offset: int) -> int:
    """Return the end of the entries (the location of the next-directory pointer)."""
    stream.seek(offset)
    (count,) = struct.unpack(layout.tagnoformat, stream.read(layout.tagnosize))
    return stream.tell() + count * layout.tagsize


@contextmanager
def _open_image(
    path: Path, *, preview: bool = False
) -> Iterator[tuple[BinaryIO, tifffile.TiffPage]]:
    if path.suffix.lower() not in (".tif", ".tiff"):
        raise StackReadError(path, "unsupported_profile", "expected .tif or .tiff")
    with ExitStack() as opened:
        try:
            stream = opened.enter_context(io_path(path).open("rb"))
            tif = opened.enter_context(tifffile.TiffFile(stream, _multifile=False))
            page = tif.pages[0]
            layout = tif.tiff
            stream.seek(_directory_end(stream, layout, page.offset))
            (next_ifd,) = struct.unpack(
                layout.offsetformat, stream.read(layout.offsetsize)
            )
            if next_ifd:
                if next_ifd == page.offset or len(tif.pages) < 2:
                    raise StackReadError(
                        path, "unreadable_tiff", "invalid next-directory pointer"
                    )
                raise StackReadError(
                    path, "unsupported_profile", "expected one image directory"
                )
            if (
                page.subifds
                or page.imagedepth != 1
                or page.photometric != 2
                or page.compression != 1
                or page.samplesperpixel != 3
                or page.bitspersample not in ((8, 16) if preview else (16,))
                or page.sampleformat != 1
                or page.extrasamples
                or page.axes not in ("YXS", "SYX")
                or min(page.imagewidth, page.imagelength) <= 0
            ):
                raise StackReadError(
                    path,
                    "unsupported_profile",
                    "expected a single uncompressed unsigned 16-bit RGB raster",
                )
            if (
                len(tif.series) != 1
                or tif.series[0].size != page.size
                or len(tif.series[0]) != 1
            ):
                raise StackReadError(
                    path, "unsupported_profile", "expected one logical RGB image"
                )
        except StackReadError:
            raise
        except FileNotFoundError as error:
            raise StackReadError(path, "missing_file", str(error)) from error
        except (
            OSError,
            ValueError,
            TypeError,
            struct.error,
            IndexError,
            OverflowError,
        ) as error:
            raise StackReadError(path, "unreadable_tiff", str(error)) from error
        yield stream, page


def inspect_tiff(path: Path, *, fingerprint: bool = False) -> TiffHeader:
    """Read the header and optionally hash source bytes for a saved ROI review."""
    with _open_image(path) as (stream, page):
        digest = None
        if fingerprint:
            try:
                stream.seek(0)
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            except OSError as error:
                raise StackReadError(path, "file_access_error", str(error)) from error
        return TiffHeader(ImageSize(page.imagewidth, page.imagelength), digest)


def _metadata_ranges(
    stream: BinaryIO, page: tifffile.TiffPage, file_size: int
) -> Iterator[tuple[int, int]]:
    """Enumerate the header, directories and out-of-line tag payloads as half-open ranges."""
    layout = page.parent.tiff
    yield 0, 16 if page.parent.is_bigtiff else 8
    pending = [page.offset]
    visited = set()
    while pending:
        start = pending.pop()
        if start in visited:
            continue
        visited.add(start)
        end = _directory_end(stream, layout, start)
        if end + layout.offsetsize > file_size:
            raise ValueError("directory extends beyond end of file")
        yield start, end + layout.offsetsize
        while stream.tell() < end:
            code, dtype, count, inline = struct.unpack(
                layout.tagheaderformat, stream.read(layout.tagsize)
            )
            value_format = tifffile.TIFF.DATA_FORMATS.get(dtype)
            if value_format is None:
                raise ValueError(f"unknown data type for tag {code}")
            length = count * struct.calcsize(value_format)
            is_pointer = dtype in (13, 18) or code in (330, 34665, 34853, 40965)
            if length > layout.tagoffsetthreshold:
                (offset,) = struct.unpack(layout.offsetformat, inline)
                if offset + length > file_size:
                    raise ValueError(f"tag {code} extends beyond end of file")
                yield offset, offset + length
                if is_pointer:
                    resume = stream.tell()
                    stream.seek(offset)
                    inline = stream.read(length)
                    stream.seek(resume)
            if is_pointer:
                if dtype not in (4, 13, 16, 18):
                    raise ValueError(f"invalid directory pointer in tag {code}")
                pending.extend(
                    p
                    for (p,) in struct.iter_unpack(
                        layout.byteorder + value_format, inline[:length]
                    )
                    if p
                )
        (following,) = struct.unpack(
            layout.offsetformat, stream.read(layout.offsetsize)
        )
        if following:
            pending.append(following)


def _check_segments(page: tifffile.TiffPage, stream: BinaryIO) -> None:
    """Reject missing or short segments before the decoder can pad them."""
    file_size = stream.seek(0, 2)
    metadata = tuple(_metadata_ranges(stream, page, file_size))
    count = prod(page.chunked)
    if len(page.dataoffsets) != count or len(page.databytecounts) != count:
        raise ValueError("incomplete strip or tile table")
    for i, (offset, length) in enumerate(zip(page.dataoffsets, page.databytecounts)):
        if page.is_tiled:
            required = page.dtype.itemsize * prod(page.chunks)
        else:
            strips = (page.imagelength + page.rowsperstrip - 1) // page.rowsperstrip
            row = (i % strips) * page.rowsperstrip
            rows = min(page.rowsperstrip, page.imagelength - row)
            channels = 3 if page.planarconfig == 1 else 1
            required = page.dtype.itemsize * rows * page.imagewidth * channels
        if offset <= 0 or length < required or offset + length > file_size:
            raise ValueError(f"missing or truncated pixel segment {i}")
        if any(offset < end and start < offset + length for start, end in metadata):
            raise ValueError(f"pixel segment {i} overlaps TIFF metadata")


def decode_tiff(
    path: Path, *, expected_sha256: str | None = None
) -> NDArray[np.uint16]:
    """Decode one read-only (height, width, RGB) array from the original TIFF."""
    return _decode(path, expected_sha256, False)


def preview_tiff(path: Path, expected_sha256: str) -> NDArray[np.uint16]:
    return _decode(path, expected_sha256, True)


def _decode(
    path: Path, expected_sha256: str | None, preview: bool
) -> NDArray[np.uint16]:
    with _open_image(path, preview=preview) as (stream, page):
        try:
            if expected_sha256 is not None:
                stream.seek(0)
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected_sha256:
                    raise StackReadError(
                        path, "source_changed", "TIFF differs from inspected content"
                    )
            _check_segments(page, stream)
            pixels = page.asarray(maxworkers=1)
            if preview and pixels.dtype == np.uint8:
                pixels = pixels.astype(np.uint16) * 257
            if page.axes == "SYX":
                pixels = np.moveaxis(pixels, 0, -1)
            if (
                pixels.shape != (page.imagelength, page.imagewidth, 3)
                or pixels.dtype != np.uint16
            ):
                raise ValueError("unexpected decoded sample shape or type")
        except StackReadError:
            raise
        except (
            ValueError,
            OSError,
            struct.error,
            IndexError,
            OverflowError,
            NotImplementedError,
        ) as error:
            raise StackReadError(path, "pixel_decode_error", str(error)) from error
        pixels.setflags(write=False)
        return pixels
