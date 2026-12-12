"""Command-line access to recording inspection and saved analysis."""

import argparse
import signal
import sys
import traceback
from collections.abc import Sequence
from pathlib import Path
from threading import Event
from types import FrameType
from typing import TYPE_CHECKING

from .domain import RecordingId, RegistryStack
from .storage.registry import (
    RegistryError,
    SelectionError,
    read_registry,
    resolve_scope,
)

if TYPE_CHECKING:
    from .workflow import Progress


def _selector_args(argv: Sequence[str]) -> tuple[list[str], list[str]]:
    """Bind the final ID with '=' so argparse accepts leading hyphens."""
    tokens = list(argv)
    if "--recording" not in tokens:
        return tokens, []
    start = tokens.index("--recording")
    end = start + 1
    if tokens[end : end + 1] == ["--"]:
        # Explicit literal mode consumes all remaining IDs, even option names.
        ids = tokens[end + 1 :]
        end = len(tokens)
    else:
        while (
            end < len(tokens)
            and not tokens[end].startswith("--")
            and tokens[end] != "-h"
        ):
            end += 1
        ids = tokens[start + 1 : end]
    if len(ids) not in (1, 3):
        raise SelectionError("use --recording with ID or OBJECT SESSION ID")
    tokens[start:end] = ["--recording=" + ids[-1]]
    return tokens, ids[:-1]


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="afs", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in (
        (
            "validate",
            "Inspect registry entries, TIFF headers, geometry and saved ROI reviews.",
        ),
        (
            "analyze",
            "Save diagnostic red-channel means for stacks and verified detail regions.",
        ),
    ):
        command = commands.add_parser(
            name, help=description, description=description, allow_abbrev=False
        )
        command.add_argument(
            "--registry",
            required=True,
            type=Path,
            help="Path to a version-1 JSON registry",
        )
        scope = command.add_mutually_exclusive_group(required=True)
        scope.add_argument(
            "--all",
            action="store_true",
            help="Include every recording in registry order",
        )
        scope.add_argument(
            "--recording",
            action="append",
            metavar="[OBJECT SESSION] ID",
            help="Local or scoped ID. For IDs resembling options, end the command with --recording -- followed by the IDs.",
        )
        if name == "analyze":
            command.add_argument(
                "--output-root",
                type=Path,
                default=Path("results"),
                help="Parent directory for saved runs (default: results)",
            )
    try:
        tokens, parents = _selector_args(sys.argv[1:] if argv is None else argv)
    except SelectionError as error:
        parser.error(str(error))
    args = parser.parse_args(tokens)
    if args.recording:
        ids = parents + args.recording
        if len(args.recording) != 1 or any(not item.strip() for item in ids):
            parser.error("use --recording once with ID or OBJECT SESSION ID")
        args.recording = ids[0] if len(ids) == 1 else RecordingId(*ids)
    return args


def _label(recording: RecordingId) -> str:
    return f"{recording.object_id}/{recording.session_id}/{recording.recording_id}"


def _validate(args: argparse.Namespace, cancel: Event) -> int:
    from .storage.inspection import inspect_recording_inputs

    registry = read_registry(args.registry)
    records = resolve_scope(registry, recording=args.recording, all_recordings=args.all)

    def before_header(stack: RegistryStack, completed: int, total: int) -> None:
        if cancel.is_set():
            raise KeyboardInterrupt

    findings = 0
    for index, record in enumerate(records, 1):
        if cancel.is_set():
            raise KeyboardInterrupt
        label = _label(record.id)
        print(f"inspect {index}/{len(records)} {label}", file=sys.stderr)
        inspection = inspect_recording_inputs(
            registry, record, before_header=before_header
        )
        findings += len(inspection.findings)
        print(
            f"{label} [{record.role}] headers={len(inspection.headers)}/{len(record.stacks)} "
            f"roi_verified={inspection.verified} findings={len(inspection.findings)}"
        )
        for finding in inspection.findings:
            print(
                f"{label} {finding.reason.code}: {finding.reason.explanation}",
                file=sys.stderr,
            )
    if cancel.is_set():
        raise KeyboardInterrupt
    print(
        f"recordings={len(records)} findings={findings} (registry, TIFF headers, geometry and saved ROI reviews only)"
    )
    return 0


def _progress(event: "Progress") -> None:
    parts = [event.stage, f"{event.completed}/{event.total}"]
    if event.recording:
        parts.append(_label(event.recording))
    if event.stack:
        parts.append(event.stack.stack_id)
    if event.metric_id:
        parts.append(event.metric_id)
    print(*parts, file=sys.stderr)


def _analyze(args: argparse.Namespace, cancel: Event) -> int:
    from .analysis.diagnostics import DIAGNOSTICS
    from .analysis.metrics import MetricCatalog
    from .runs import analyze_and_save, read_run

    print(
        "Diagnostic red-channel means only. Scientific metrics await pilot approval.",
        file=sys.stderr,
    )
    directory = analyze_and_save(
        args.registry,
        MetricCatalog(DIAGNOSTICS),
        {metric.implementation_id: {} for metric in DIAGNOSTICS},
        recordings=args.recording,
        output_root=args.output_root,
        progress=_progress,
        cancel=cancel,
    )
    run = read_run(directory)
    for record in run["recordings"]:
        label = _label(RecordingId(**record["recording"]))
        for finding in record["findings"]:
            reason = finding["reason"]
            print(f"{label} {reason['code']}: {reason['explanation']}", file=sys.stderr)
    print(
        run["status"],
        *(f"{key}={value}" for key, value in run["diagnostics"].items()),
        file=sys.stderr,
    )
    print(directory)
    return 130 if run["status"] == "cancelled" else 0


def main(argv: Sequence[str] | None = None) -> int:
    # Windows pipes otherwise default to a legacy code page, even for valid paths.
    for stream in (sys.stdout, sys.stderr):
        if (
            stream in (sys.__stdout__, sys.__stderr__)
            and stream is not None
            and not stream.isatty()
        ):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = _arguments(argv)
    cancel = Event()

    def interrupt(signum: int, frame: FrameType | None) -> None:
        cancel.set()

    previous = signal.signal(signal.SIGINT, interrupt)
    try:
        if args.command == "validate":
            return _validate(args, cancel)
        return _analyze(args, cancel)
    except SelectionError as error:
        print(f"afs: {error}", file=sys.stderr)
        return 2
    except (OSError, RegistryError) as error:
        print(
            f"afs: {error}", *getattr(error, "__notes__", ()), sep="\n", file=sys.stderr
        )
        return 1
    except KeyboardInterrupt:
        print("cancelled", file=sys.stderr)
        return 130
    except Exception:
        traceback.print_exc()
        return 1
    finally:
        signal.signal(signal.SIGINT, previous)
