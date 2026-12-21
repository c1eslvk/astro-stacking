"""Freeze a reviewed event plan without modifying any measurement source."""

import json
from datetime import date
from pathlib import Path

from ..analysis.repeatability import Cohort
from .h3_sources import grid, read_source, require
from .history import unique


def load(path: Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    require(
        isinstance(doc, dict)
        and doc.get("version") == 1
        and isinstance(doc.get("records"), list),
        "Expected a version 1 H3 manifest",
    )
    for row in doc["records"]:
        require(isinstance(row, dict), "Invalid H3 record")
        if row.get("source"):
            row["source"] = str((path.parent / row["source"]).resolve())
    return doc


def draft(paths: list[Path]) -> dict:
    records = []
    percentages = []
    for path in paths:
        checksum, clips = read_source(path)
        for c in clips:
            if not percentages and c.role == "main":
                percentages = list(c.grid)
            records.append(
                dict(
                    source=str(path.resolve()),
                    sha256=checksum,
                    run=c.run,
                    target=c.target,
                    session=c.session,
                    recording=c.recording,
                    family=c.family,
                    event=c.session,
                    date="",
                    stratum="default",
                    review="pending" if c.role == "main" else "exclude",
                    note="" if c.role == "main" else "pilot",
                    flags=c.flags,
                    metadata=c.metadata,
                    errors=c.errors,
                    roi=c.roi,
                    grid=list(c.grid),
                    role=c.role,
                )
            )
    return dict(
        version=1,
        percentages=percentages or [5, 10, 25, 50, 75, 100],
        sharpness_band=0,
        noise_band=0,
        records=records,
    )


def check_destination(plan: dict, root: Path) -> None:
    for row in plan["records"]:
        if row.get("source") and root.resolve().is_relative_to(
            Path(row["source"]).resolve().parent
        ):
            raise ValueError("Choose an output root outside the source run.")


def prepare(plan: dict) -> Cohort:
    try:
        return _prepare(plan)
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError(f"Invalid repeatability manifest: {exc}") from exc


def _prepare(plan: dict) -> Cohort:
    require(
        plan["version"] == 1 and isinstance(plan["records"], list), "Invalid manifest"
    )
    cohort = Cohort(grid(plan["percentages"]))
    sources = {}
    owners = {}
    conflicts = set()
    entries = []
    dates = {}
    sessions = {}
    for i, r in enumerate(plan["records"]):

        def label(name: str) -> str:
            value = r[name]
            require(
                isinstance(value, str) and value.strip(), f"Row {i + 1}: missing {name}"
            )
            return value.strip()

        target = label("target").casefold()
        require(target in {"jupiter", "saturn", "moon"}, "Unknown object")
        event = label("event")
        stratum = label("stratum")
        review = label("review")
        require(
            review in {"include", "exclude", "missing"},
            f"Row {i + 1}: review pending. Choose include, exclude or missing.",
        )
        reason = r.get("note", "").strip()
        info = dict(
            target=target,
            stratum=stratum,
            event=event,
            recording=r.get("recording", ""),
            run=r.get("run", ""),
        )
        if review == "exclude":
            require(reason, "Exclusion requires a reason")
            cohort.exclusions.append(dict(**info, reason=reason))
            continue
        when = date.fromisoformat(label("date")).isoformat()
        group = cohort.groups.setdefault((target, stratum), {})
        group.setdefault(event, [])
        for k, v in [
            ((target, "event", event), when),
            ((target, "night", when), event),
        ]:
            require(
                dates.setdefault(k, v) == v,
                "Map one observing night to one event per target",
            )
        if review == "missing":
            require(
                reason and not r.get("source"),
                "Missing events need a reason and no source",
            )
            cohort.exclusions.append(dict(**info, reason=reason))
            continue
        path = Path(label("source")).resolve()
        if path not in sources:
            sources[path] = read_source(path)
        sha, clips = sources[path]
        require(sha == r["sha256"], f"Source changed: {path}")
        matches = [
            c
            for c in clips
            if (c.target, c.session, c.recording, c.run, c.family)
            == (target, r["session"], r["recording"], r["run"], r["family"])
        ]
        require(len(matches) == 1, "Recording, run or profile differs from plan")
        c = matches[0]
        require(c.role == "main", "Only main recordings can be included.")
        require(
            sessions.setdefault((target, c.session), event) == event,
            "A source session cannot span multiple events",
        )
        if c.flags or c.family == "D74" or target == "moon":
            require(
                reason,
                f"{c.recording}: document compatibility and resolution of review flags.",
            )
        for issue in c.errors:
            cohort.exclusions.append(dict(**info, reason=issue))
        if c.grid != cohort.grid:
            cohort.exclusions.append(
                dict(**info, reason="incompatible percentage grid")
            )
            continue
        if not c.changes:
            continue
        tokens = [
            ("id", target, c.session, c.recording),
            ("event", target, event, c.recording),
        ]
        tokens.extend(("tiff", h) for h in c.hashes)
        for field in ("source_mov", "source_sha256", "mov_sha256"):
            if c.metadata.get(field):
                tokens.append(
                    (field, str(c.metadata[field]).replace(chr(92), "/").casefold())
                )
        for token in tokens:
            for j, prev, old in owners.get(token, []):
                # The same clip may supply a disjoint set of outcomes only.
                if (
                    prev["event"],
                    prev["stratum"],
                    prev["target"],
                    prev["recording"],
                    old.hashes,
                ) != (
                    event,
                    stratum,
                    target,
                    c.recording,
                    c.hashes,
                ) or old.changes.keys() & c.changes.keys():
                    conflicts.update((i, j))
            owners.setdefault(token, []).append((i, info, c))
        entries.append((i, info, c))
    require(
        cohort.groups,
        "No planned events. Include recordings or declare missing events.",
    )
    for i, info, c in entries:
        if i in conflicts:
            cohort.exclusions.append(
                dict(**info, reason="duplicate clip or conflicting identity")
            )
        else:
            cohort.groups[info["target"], info["stratum"]][info["event"]].append(c)
    return cohort
