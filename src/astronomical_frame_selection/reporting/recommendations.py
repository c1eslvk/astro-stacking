"""Shared alternatives, sensitivity and standalone A24 export."""

import csv
from dataclasses import asdict
from io import StringIO
from pathlib import Path

from ..analysis.recommendations import SENSITIVITY, Candidates, Strategy, recommend
from ..storage.paths import io_path


def report(groups: list[Candidates], strategy: Strategy, tolerance: float) -> str:
    stream = StringIO(newline="")
    writer = None
    for group in groups:
        scenarios = [
            ("selection", strategy, tolerance),
            *(("sensitivity", Strategy.BALANCED, t) for t in SENSITIVITY),
        ]
        for scenario, rule, limit in scenarios:
            result = recommend(group, rule, limit)
            for p in group.points if result.winners else (None,):
                loss, delta = result.tradeoff(p) if p else (None, None)
                row = dict(
                    run_id=group.run_id,
                    **asdict(group.recording),
                    role=group.role,
                    rule="A24",
                    scenario=scenario,
                    strategy=rule.value,
                    tolerance_percent=float(limit)
                    if rule == Strategy.BALANCED
                    else None,
                    status="unavailable"
                    if not p
                    else "recommended"
                    if p in result.winners
                    else "alternative",
                    stack_id=p.stack if p else None,
                    percentage=p.percentage if p else None,
                    sharpness_code2_per_px2=p.sharpness if p else None,
                    noise_code=p.noise if p else None,
                    on_front=p.front if p else None,
                    baseline_stack=result.baseline.stack if result.baseline else None,
                    sharpness_loss_percent=loss,
                    noise_change_code=delta,
                    rationale=result.reason,
                )
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
            if not result.winners:
                break
    if writer is None:
        raise ValueError("No recording results available.")
    return stream.getvalue()


def export(path: Path, data: str) -> None:
    target = io_path(path.absolute())
    if target.suffix.lower() != ".csv":
        raise ValueError("Choose a new CSV file.")
    for parent in target.resolve().parents:
        if any(
            (parent / name).exists()
            for name in (
                "run.json",
                "manifest.json",
                "run.log",
                "run.json.part",
                "run.log.part",
            )
        ):
            raise ValueError("Choose a location outside saved runs and publications.")
    with target.open("x", encoding="utf-8", newline="") as stream:
        stream.write(data)
