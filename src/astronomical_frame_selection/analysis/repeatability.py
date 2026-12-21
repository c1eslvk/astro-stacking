"""D85–D88. One vote per observing event, using saved signed changes."""

from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations
from math import isfinite

from ..verification.repeatability import verify
from .summaries import _median

UNITS = {"S": "code^2/px^2", "N": "code", "C5": "pp", "C3": "pp", "C7": "pp"}
type Row = dict[str, object]
type Tables = dict[str, list[Row]]


@dataclass
class Clip:
    target: str
    session: str
    recording: str
    run: str
    role: str
    family: str
    grid: tuple[float, ...]
    changes: dict[str, dict[float, float]] = field(default_factory=dict)
    front: set[float] | None = None
    hashes: set[str] = field(default_factory=set)
    metadata: dict = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    roi: str = ""


@dataclass
class Cohort:
    grid: tuple[float, ...]
    groups: dict[tuple[str, str], dict[str, list[Clip]]] = field(default_factory=dict)
    exclusions: list[Row] = field(default_factory=list)


def median(values: list) -> Fraction:
    if not values:
        raise ValueError("Empty session")
    return Fraction(_median(values))


def sign(value: Fraction, band: float) -> int:
    return int(value > band) - int(value < -band)


def classify(a: tuple[int, ...], b: tuple[int, ...]) -> str:
    if any(x * y < 0 for x, y in zip(a, b, strict=True)):
        return "conflict"
    return "agree" if a == b and 0 not in a else "neutral"


def describe(values: list) -> Row:
    if not values:
        return dict(median=None, minimum=None, maximum=None, spread=None)
    return dict(
        median=float(median(values)),
        minimum=float(min(values)),
        maximum=float(max(values)),
        spread=float(max(values) - min(values)),
    )


def _sessions(
    tables: Tables,
    base: Row,
    events: dict[str, list[Clip]],
    keys: tuple[str, ...],
    p: float,
    bands: dict[str, float],
) -> dict[str, dict[str, Fraction]]:
    results = {}
    for event, clips in sorted(events.items()):
        selected = sorted(
            (c for c in clips if all(k in c.changes for k in keys)),
            key=lambda c: (c.recording, c.run),
        )
        if not selected:
            continue
        results[event] = {}
        for key in keys:
            band = bands.get(key, 0.0)
            values = [c.changes[key][p] for c in selected]
            center = median(values)
            results[event][key] = center
            direction = sign(center, band)
            info = dict(**base, event=event, metric=key, unit=UNITS[key])
            tables["sessions"].append(
                dict(
                    **info,
                    **describe(values),
                    n=len(values),
                    direction=direction,
                    positive=sum(x > 0 for x in values),
                    negative=sum(x < 0 for x in values),
                    zero=values.count(0),
                    mixed=min(values) < 0 < max(values),
                    contributors=[c.recording for c in selected],
                    runs=[c.run for c in selected],
                )
            )
            for i, c in enumerate(selected):
                others = values[:i] + values[i + 1 :]
                reduced = median(others) if others else None
                new = sign(reduced, band) if reduced is not None else None
                status = (
                    "unavailable"
                    if new is None
                    else "unchanged"
                    if new == direction
                    else "neutral"
                    if not new
                    else "reversed"
                    if new * direction < 0
                    else "from_neutral"
                )
                tables["influence"].append(
                    dict(
                        **info,
                        recording=c.recording,
                        run=c.run,
                        change=values[i],
                        without=float(reduced) if reduced is not None else None,
                        status=status,
                    )
                )
    return results


def _pairs(
    tables: Tables,
    base: Row,
    results: dict[str, dict[str, Fraction]],
    keys: tuple[str, ...],
    planned: set[str],
    bands: dict[str, float],
) -> None:
    metric = "".join(keys)
    vectors = {
        e: tuple(sign(v[k], bands.get(k, 0.0)) for k in keys)
        for e, v in results.items()
    }
    counts = dict(agree=0, conflict=0, neutral=0)
    for a, b in combinations(results, 2):
        status = classify(vectors[a], vectors[b])
        counts[status] += 1
        tables["pairs"].append(
            dict(
                **base,
                metric=metric,
                first=a,
                second=b,
                first_signs=vectors[a],
                second_signs=vectors[b],
                status=status,
                gaps={k: float(abs(results[a][k] - results[b][k])) for k in keys},
            )
        )
    verify(list(vectors.values()), counts)
    n = len(results)
    total = sum(counts.values())
    status = (
        "conflicting"
        if counts["conflict"]
        else "consistent"
        if total and counts["agree"] == total
        else "indeterminate"
    )
    values = [v[keys[0]] for v in results.values()] if len(keys) == 1 else []
    tables["summary"].append(
        dict(
            **base,
            metric=metric,
            unit=UNITS.get(metric),
            sessions=n,
            planned=len(planned),
            missing=sorted(planned - results.keys()),
            coverage="partial" if n < len(planned) else "complete",
            evidence="insufficient"
            if n < 2
            else "preliminary"
            if n == 2
            else "descriptive",
            **counts,
            pairs=total,
            agreement_pct=100 * counts["agree"] / total if total else None,
            status=status,
            **describe(values),
            first_neutral=float(min(map(abs, values)))
            if values and status == "consistent"
            else None,
        )
    )


def analyze(cohort: Cohort, sharpness_band: float = 0, noise_band: float = 0) -> Tables:
    bands = {"S": sharpness_band, "N": noise_band}
    if any(
        type(x) not in (int, float) or not isfinite(x) or x < 0 for x in bands.values()
    ):
        raise ValueError("Neutral bands must be finite and nonnegative.")
    out = {
        name: []
        for name in ("sessions", "pairs", "summary", "influence", "pareto", "coverage")
    }
    out["exclusions"] = list(cohort.exclusions)
    for (target, stratum), events in sorted(cohort.groups.items()):
        identity = dict(target=target, stratum=stratum)
        counts = {
            e: sum(c.changes.keys() >= {"S", "N"} for c in clips)
            for e, clips in sorted(events.items())
        }
        scopes = {"joint": ("S", "N")}
        for key in UNITS:
            if any(key in c.changes for clips in events.values() for c in clips):
                scopes[key + "_only"] = (key,)
        for p in cohort.grid:
            for event, clips in sorted(events.items()):
                fronts = [c.front for c in clips if c.front is not None]
                if fronts:
                    out["pareto"].append(
                        dict(
                            **identity,
                            event=event,
                            percentage=p,
                            on_front=sum(p in f for f in fronts),
                            eligible=len(fronts),
                        )
                    )
            if p == 100:
                continue
            for scope, keys in scopes.items():
                base = dict(**identity, scope=scope, percentage=p)
                results = _sessions(out, base, events, keys, p, bands)
                for key in keys:
                    _pairs(out, base, results, (key,), set(events), bands)
                if scope == "joint":
                    _pairs(out, base, results, keys, set(events), bands)
        totals = defaultdict(int)
        for row in out["summary"]:
            if (
                row["target"] == target
                and row["stratum"] == stratum
                and row["metric"] == "SN"
            ):
                totals[row["status"]] += 1
        full = len(counts) >= 3 and all(counts.values())
        out["coverage"].append(
            dict(
                **identity,
                planned=len(counts),
                common_recordings=counts,
                d02_deviation=len(counts) < 3
                or any(n not in (3, 4) for n in counts.values()),
                consistent=totals["consistent"],
                conflicting=totals["conflicting"],
                indeterminate=totals["indeterminate"],
                full_grid_consistent=full
                and totals["consistent"] == len(cohort.grid) - 1,
            )
        )
    return out
