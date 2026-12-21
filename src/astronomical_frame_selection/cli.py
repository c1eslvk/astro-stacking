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

from .domain import RecordingId
from .storage.registry import RegistryError, SelectionError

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
            "Inspect registry entries, TIFF headers, SHA-256, duplicate inputs, geometry and saved ROI reviews. Use --all to check across recordings.",
        ),
        (
            "analyze",
            "Save diagnostic means, verified local RMS contrast or planetary sharpness and noise.",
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
                "--profile",
                choices=("diagnostic", "planetary", "contrast", "lunar"),
                default="diagnostic",
                help="Lunar: verified Moon detail, residual variation and contrast, no recommendations. Contrast: verified detail RMS for Jupiter, Saturn or Moon. Planetary: verified main Jupiter or Saturn disk ROI, D74 metrics and Pareto. Default: diagnostic red means.",
            )
            command.add_argument(
                "--output-root",
                type=Path,
                default=Path("results"),
                help="Parent directory for saved runs (default: results)",
            )
    h3 = commands.add_parser(
        "repeatability",
        help="Compare saved changes across observing events.",
        allow_abbrev=False,
    )
    mode = h3.add_mutually_exclusive_group(required=True)
    mode.add_argument("--manifest", type=Path, help="Reviewed H3 JSON plan")
    mode.add_argument(
        "--draft",
        type=Path,
        nargs="+",
        help="Create a pending plan from run.json or D74 manifest.json files",
    )
    h3.add_argument("--output-root", type=Path, default=Path("results"))
    from .analysis.recommendations import DEFAULT, Strategy

    choice = commands.add_parser(
        "recommend",
        help="Compare verified saved scores without rescoring.",
        allow_abbrev=False,
    )
    choice.add_argument(
        "source", type=Path, help="Run directory, run.json or D74 manifest.json"
    )
    choice.add_argument(
        "--strategy", choices=list(Strategy), type=Strategy, default=Strategy.BALANCED
    )
    choice.add_argument(
        "--tolerance",
        type=float,
        default=float(DEFAULT),
        help="Balanced loss in percent (default 5)",
    )
    choice.add_argument("--output", type=Path, help="New CSV path (default stdout)")
    try:
        tokens, parents = _selector_args(sys.argv[1:] if argv is None else argv)
    except SelectionError as error:
        parser.error(str(error))
    args = parser.parse_args(tokens)
    if args.command == "recommend":
        if not 0 <= args.tolerance <= 100:
            parser.error("Tolerance must be between 0 and 100 percent.")
        return args
    if args.command == "repeatability":
        return args
    if args.recording:
        ids = parents + args.recording
        if len(args.recording) != 1 or any(not item.strip() for item in ids):
            parser.error("use --recording once with ID or OBJECT SESSION ID")
        args.recording = ids[0] if len(ids) == 1 else RecordingId(*ids)
    return args


def _label(recording: RecordingId) -> str:
    return f"{recording.object_id}/{recording.session_id}/{recording.recording_id}"


def _validate(args: argparse.Namespace, cancel: Event) -> int:
    from .workflow import validate

    def report(event: "Progress") -> None:
        if event.stage == "inspect":
            print(
                f"inspect {event.completed + 1}/{event.total} {_label(event.recording)}",
                file=sys.stderr,
            )

    findings = warnings = count = 0
    for record, inspection in validate(args.registry, args.recording, cancel, report):
        count += 1
        label = _label(record.id)
        findings += len(inspection.findings)
        warnings += len(inspection.warnings)
        print(
            f"{label} [{record.role}] headers={len(inspection.headers)}/{len(record.stacks)} "
            f"roi_verified={inspection.verified} findings={len(inspection.findings)}"
        )
        for warning in inspection.warnings:
            print(
                f"{label} warning {warning.code}: {warning.explanation}",
                file=sys.stderr,
            )
        for finding in inspection.findings:
            print(
                f"{label} {finding.reason.code}: {finding.reason.explanation}",
                file=sys.stderr,
            )
    if cancel.is_set():
        raise KeyboardInterrupt
    print(
        f"recordings={count} findings={findings} warnings={warnings} (registry, TIFF headers, SHA-256, geometry and saved ROI reviews only)"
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
    from .runs import read_run, run_profile

    print(
        "Planetary S and N with independent verification."
        if args.profile == "planetary"
        else "Lunar S, N and local contrast. Review terrain and alignment. No recommendation."
        if args.profile == "lunar"
        else "Verified local contrast (5 px primary, 3 and 7 px sensitivity)."
        if args.profile == "contrast"
        else "Diagnostic red-channel means only.",
        file=sys.stderr,
    )
    directory = run_profile(
        args.registry,
        args.recording,
        args.output_root,
        _progress,
        cancel,
        profile=args.profile,
    )
    run = read_run(directory)
    if args.profile in ("planetary", "contrast", "lunar"):
        exclusions = dict.fromkeys(
            (
                row["object_id"],
                row["session_id"],
                row["recording_id"],
                row["metric_id"],
                row["reason"],
                row["explanation"],
            )
            for row in run["tables"]["measurements"]
            if row["reason"] and row["reason"] != "verification_failed"
        )
        for obj, session, recording, metric, reason, explanation in exclusions:
            print(
                f"{obj}/{session}/{recording} {metric} {reason}: {explanation}",
                file=sys.stderr,
            )
    for record in run["recordings"]:
        label = _label(RecordingId(**record["recording"]))
        for row in record.get("lunar_reviews", []):
            if row["flags"]:
                print(
                    f"{label} {row['stack']['stack_id']} {row['metric']} review: {', '.join(row['flags'])}",
                    file=sys.stderr,
                )
        for check in record.get("verification", []):
            if check["failure"]:
                print(
                    f"{label} verification_failed: {check['failure']['explanation']}",
                    file=sys.stderr,
                )
        for warning in record["inspection"].get("warnings", []):
            print(
                f"{label} warning {warning['code']}: {warning['explanation']}",
                file=sys.stderr,
            )
        for finding in record["findings"]:
            reason = finding["reason"]
            print(f"{label} {reason['code']}: {reason['explanation']}", file=sys.stderr)
    print(
        run["status"],
        *(f"{key}={value}" for key, value in run["diagnostics"].items()),
        file=sys.stderr,
    )
    print(directory)
    if run["status"] == "cancelled":
        return 130
    return 1 if run["diagnostics"].get("verification_failures") else 0


def _recommend(args: argparse.Namespace) -> int:
    from .reporting.recommendations import export, report
    from .runs import read_run
    from .storage.history import read_history
    from .storage.recommendations import from_history, from_snapshot

    path = args.source
    try:
        if path.name == "manifest.json":
            groups = from_history(read_history(path))
        else:
            groups = from_snapshot(
                read_run(path.parent if path.name == "run.json" else path)
            )
        data = report(groups, args.strategy, args.tolerance)
        if args.output:
            export(args.output, data)
            print(args.output)
        else:
            print(data.replace("\r\n", "\n"), end="")
    except ValueError as error:
        print(f"afs: {error}", file=sys.stderr)
        return 1
    return 0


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
    if args.command == "repeatability":
        import json

        from .reporting.repeatability import export
        from .storage.repeatability import check_destination, draft, load

        try:
            if args.draft:
                plan = draft(args.draft)
                path = args.output_root.resolve() / "h3-draft.json"
                check_destination(plan, path.parent)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("x", encoding="utf-8") as stream:
                    json.dump(
                        plan, stream, indent=2, ensure_ascii=False, allow_nan=False
                    )
            else:
                path = export(load(args.manifest), args.output_root)
            print(path)
            return 0
        except (ValueError, OSError, ArithmeticError) as error:
            print(f"afs: {error}", file=sys.stderr)
            return 1
    if args.command == "recommend":
        try:
            return _recommend(args)
        except OSError as error:
            print(f"afs: {error}", file=sys.stderr)
            return 1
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
