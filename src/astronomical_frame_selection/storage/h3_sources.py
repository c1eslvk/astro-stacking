"""Read-only, version-specific H3 adapters. No image access."""

import hashlib
import json
import re
from collections import defaultdict
from math import isfinite
from pathlib import Path

from ..analysis import lunar, planetary
from ..analysis.contrast import CONTRAST, WINDOWS
from ..analysis.repeatability import Clip
from ..runs import read_run
from ..verification.planetary import CONTRAST_LIMITS, LIMITS, LUNAR_LIMITS
from .history import read_history, unique

FAMILIES = {
    "planetary.scalar.v1": (planetary.PLANETARY, LIMITS),
    "moon.scalar.v1": (lunar.LUNAR, LUNAR_LIMITS),
    "contrast.integer.v1": (CONTRAST, CONTRAST_LIMITS),
}
NAMES = {
    planetary.SHARPNESS_ID: "S",
    planetary.NOISE_ID: "N",
    lunar.SHARP: "S",
    lunar.NOISE: "N",
    **{k: f"C{w}" for k, w in WINDOWS.items()},
}


def require(test: object, message: str) -> None:
    if not test:
        raise ValueError(message)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def grid(values: list) -> tuple[float, ...]:
    result = tuple(sorted(float(x) for x in values))
    require(
        len(result) >= 2
        and len(set(result)) == len(result)
        and result[0] > 0
        and result[-1] == 100
        and all(isfinite(x) for x in result),
        "Expected distinct positive percentages including 100 and a tested setting.",
    )
    return result


def _front(values: dict[float, tuple[float, float]]) -> set[float]:
    return {
        p
        for p, (s, n) in values.items()
        if not any(a >= s and b <= n and (a > s or b < n) for a, b in values.values())
    }


def _history(path: Path) -> list[Clip]:
    study = read_history(path)
    percentages = grid(study.start["config"]["percentages"])
    groups = defaultdict(list)
    for r in study.tables["scores"]:
        groups[(r["planet"], r["session"], r["recording"])].append(r)
    clips = []
    for (target, session, record), rows in groups.items():
        clip = Clip(
            target.casefold(),
            session,
            record,
            study.manifest["run"],
            "main",
            "D74",
            percentages,
        )
        clips.append(clip)
        require(clip.target in ("jupiter", "saturn"), "Unknown D74 target")
        values = {}
        clip.roi = rows[0]["roi_sha256"]
        for r in rows:
            require(
                r["sharpness_unit"] == "code^2/px^2"
                and r["noise_unit"] == "code"
                and r["noise_pixels"] == "64"
                and r["centers"] == ("120" if clip.target == "jupiter" else "48")
                and r["roi_sha256"] == clip.roi,
                "Incompatible D74 definition",
            )
            require(
                re.fullmatch("[0-9a-f]{64}", r["tiff_sha256"])
                and re.fullmatch("[0-9a-f]{64}", clip.roi),
                "Invalid historical identity",
            )
            clip.hashes.add(r["tiff_sha256"])
            values[float(r["percent"])] = (float(r["sharpness"]), float(r["noise"]))
        require(
            grid([r["percent"] for r in rows]) == percentages
            and len({r["stack"] for r in rows}) == len(rows),
            "Incomplete D74 settings",
        )
        require(
            all(isfinite(v) and v >= 0 for pair in values.values() for v in pair),
            "Invalid D74 score",
        )
        for i, key in enumerate(("S", "N")):
            changes = {
                float(r["percent"]): float(r[("delta_sharpness", "delta_noise")[i]])
                for r in rows
            }
            require(
                all(changes[p] == v[i] - values[100][i] for p, v in values.items()),
                "Inconsistent D74 differences",
            )
            clip.changes[key] = changes
        clip.front = _front(values)
        require(
            all(r["pareto"] == str(float(r["percent"]) in clip.front) for r in rows),
            "Inconsistent D74 front",
        )
    return clips


def _number(value: object) -> bool:
    return type(value) in (float, int) and isfinite(value)


def _metric(
    clip: Clip, rec: dict, rows: dict, definition, headers: dict, limits: dict
) -> dict:
    key = definition.implementation_id
    by_id = {}
    for name in ("measurements", "comparisons", "verification"):
        items = [r for r in rows[name] if r["metric_id"] == key]
        indexed = {
            r["stack"]["stack_id"] if name == "verification" else r["stack_id"]: r
            for r in items
        }
        require(
            len(items) == len(indexed) == len(headers)
            and indexed.keys() == headers.keys(),
            f"incomplete {name}",
        )
        by_id[name] = indexed
    absolute = {}
    differences = {}
    reference = next(s for s, p in headers.items() if p == 100)
    rois = [
        r
        for r in rec["inspection"]["roi"]["regions"]
        if r["purpose"] == definition.purpose.value
    ]
    require(len(rois) == 1, "ambiguous ROI")
    roi = rois[0]
    size = (
        (16, 16)
        if key == lunar.NOISE
        else (8, 8)
        if key == planetary.NOISE_ID
        else (32, 32)
        if clip.target == "moon"
        else planetary.DETAIL_SIZE[clip.target]
    )
    require((roi["width"], roi["height"]) == size, "wrong ROI dimensions")
    for stack, p in headers.items():
        a, b, v = (
            by_id[name][stack]
            for name in ("measurements", "comparisons", "verification")
        )
        require(
            all(
                r["status"] == "available"
                and r["unit"] == definition.unit
                and float(r["percentage"]) == p
                and r["roi_id"] == roi["region_id"]
                and _number(r["value"])
                for r in (a, b)
            ),
            "unavailable or incompatible values",
        )
        require(
            not v["failure"]
            and v["stack"]["recording"] == rec["recording"]
            and v["roi_id"] == roi["region_id"]
            and v["primary"] == a["value"]
            and v["primary_delta"] == b["value"]
            and b["reference_stack_id"] == reference,
            "unverified identity or difference",
        )
        x, y = v["primary"], v["independent"]
        eps, rel = limits[key]
        require(
            _number(y)
            and min(x, y) >= 0
            and abs(x - y) <= max(eps, rel * max(x, y))
            and _number(v["independent_delta"])
            and _number(v["delta_limit"])
            and abs(b["value"] - v["independent_delta"]) <= v["delta_limit"],
            "scalar mismatch",
        )
        require(
            all(
                0 <= v["stages"][stage]["max_fraction_of_limit"] <= 1
                for stage in (key, "change")
            ),
            "unverified stages",
        )
        absolute[p] = x
        differences[p] = b["value"]
    for stack, p in headers.items():
        v = by_id["verification"][stack]
        require(
            differences[p] == absolute[p] - absolute[100]
            and v["independent_delta"]
            == v["independent"] - by_id["verification"][reference]["independent"],
            "inconsistent reference subtraction",
        )
    clip.changes[NAMES[key]] = {
        p: d * (100 if key in WINDOWS else 1) for p, d in differences.items()
    }
    return absolute


def _native(path: Path) -> list[Clip]:
    saved = read_run(path.parent)
    require(saved["status"] == "complete", "Only complete runs are supported")
    settings = saved["settings"]
    verification = settings.get("verification") or {}
    family = verification.get("method")
    require(family in FAMILIES, "Choose verified planetary, lunar or contrast results")
    definitions, limits = FAMILIES[family]
    require(
        verification["limits"] == {k: list(v) for k, v in limits.items()}
        and verification["change_ulp_per_subtraction"] == 1,
        "Unexpected numerical checks",
    )
    expected = [
        dict(
            implementation_id=m.implementation_id,
            scientific_outcome=m.scientific_outcome,
            unit=m.unit,
            purpose=m.purpose.value,
            parameters=dict(m.defaults),
        )
        for m in definitions
    ]
    require(
        settings["metrics"] == expected, "Incompatible measurement definition or unit"
    )
    registry = settings["registry"]
    recordings = {
        (o["object_id"], s["session_id"], r["id"]["recording_id"]): r
        for o in registry["objects"]
        for s in o["sessions"]
        for r in s["recordings"]
    }
    clips = []
    for rec in saved["recordings"]:
        rid = rec["recording"]
        target, event, name = (
            rid[k] for k in ("object_id", "session_id", "recording_id")
        )
        role = rec["role"]
        original = recordings[target, event, name]
        require(original["role"] == role, "Recording role mismatch")
        clip = Clip(
            target.casefold(),
            event,
            name,
            saved["run_id"],
            role,
            family,
            grid(registry["expected_percentages"][role]),
            metadata=original["metadata"],
        )
        clips.append(clip)
        if clip.target == "moon":
            evidence = str(clip.metadata).casefold()
            if (
                "d3200" in evidence
                or "e9366f209a515dcefd6b14f4ca8c5d0689548294f65199e65f7c96e10f436659"
                in evidence
            ):
                clip.errors.append("technical lunar material")
                continue
        inspection = rec["inspection"]
        clip.roi = inspection.get("review_scope_sha256") or ""
        clip.flags = sorted(
            {
                flag
                for review in rec.get("lunar_reviews", [])
                for flag in review["flags"]
            }
            | {w["code"] for w in inspection.get("warnings", [])}
        )
        if (
            role != "main"
            or not inspection["verified"]
            or not clip.roi
            or rec["findings"]
            or not rec["compared"]
        ):
            clip.errors.append("pilot or unresolved recording review")
            continue
        if (
            clip.target not in ("moon", "jupiter", "saturn")
            or (family.startswith("moon") and clip.target != "moon")
            or (family.startswith("planetary") and clip.target == "moon")
        ):
            clip.errors.append("unsupported object for profile")
            continue
        headers = {}
        for h in inspection["headers"]:
            item = h["stack"]
            require(item["id"]["recording"] == rid, "Header identity mismatch")
            headers[item["id"]["stack_id"]] = float(item["retained_percent"])
            sha = h["header"]["sha256"]
            require(re.fullmatch("[a-f0-9]{64}", sha), "Missing TIFF hash")
            clip.hashes.add(sha)
        if tuple(sorted(headers.values())) != clip.grid or len(headers) != len(
            inspection["headers"]
        ):
            clip.errors.append("incomplete or duplicate settings")
            continue
        rows = {
            k: [
                r
                for r in saved["tables"][k]
                if all(r[a] == b for a, b in rid.items()) and r["role"] == role
            ]
            for k in ("measurements", "comparisons", "pareto", "eligibility")
        }
        rows["verification"] = rec["verification"]
        if not any(
            r["purpose"] == "main_paired_comparison"
            and r["eligible"]
            and not r["exclusions"]
            for r in rows["eligibility"]
        ):
            clip.errors.append("ineligible paired series")
            continue
        scores = {}
        for definition in definitions:
            key = NAMES[definition.implementation_id]
            try:
                scores[key] = _metric(clip, rec, rows, definition, headers, limits)
            except ValueError as exc:
                clip.errors.append(f"{key}: {exc}")
        if family.startswith("planetary") and scores.keys() >= {"S", "N"}:
            values = {p: (scores["S"][p], scores["N"][p]) for p in clip.grid}
            front = _front(values)
            if (
                len(rows["pareto"]) == len(headers)
                and {r["stack_id"] for r in rows["pareto"]} == headers.keys()
                and all(
                    (r["sharpness"], r["noise"]) == values[headers[r["stack_id"]]]
                    and r["on_front"] == (headers[r["stack_id"]] in front)
                    for r in rows["pareto"]
                )
            ):
                clip.front = front
            else:
                clip.errors.append("missing or inconsistent front")
    return clips


def read_source(path: Path) -> tuple[str, list[Clip]]:
    path = path.resolve()
    require(
        path.name in ("run.json", "manifest.json"),
        "Select run.json or D74 manifest.json",
    )
    before = digest(path)
    try:
        json.loads(path.read_bytes(), object_pairs_hook=unique)
        clips = _native(path) if path.name == "run.json" else _history(path)
        require(
            clips
            and len({(c.target, c.session, c.recording) for c in clips}) == len(clips),
            "Empty or duplicate recording inventory",
        )
        require(before == digest(path), "Source changed during review")
        return before, clips
    except (
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        OverflowError,
        StopIteration,
    ) as error:
        raise ValueError(f"Invalid source {path.name}: {error}") from error
