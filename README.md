# Astronomical Frame Selection

Master’s thesis topic

> Analiza wpływu metod i parametrów selekcji klatek na jakość obrazów astronomicznych uzyskiwanych metodą stackowania

## Project documentation

| Document | Contents |
| --- | --- |
| [Project overview](docs/PROJECT_OVERVIEW.md) | Thesis objectives, scope, limitations, and deliverables |
| [Requirements](docs/REQUIREMENTS.md) | Application behavior, validation, interfaces, exports, and performance |
| [Research methodology](docs/RESEARCH_METHODOLOGY.md) | Hypotheses, design, measurement, and analysis |
| [Experiment protocol](docs/EXPERIMENT_PROTOCOL.md) | Acquisition, processing, registry, ROI, and reproducibility |
| [Pilot study](docs/PILOT_STUDY.md) | Pilot dataset, metric validation, benchmarks, and approval criteria |
| [Architecture](docs/ARCHITECTURE.md) | Approved software design, component boundaries, data flow, and operational behavior |
| [Data formats](docs/DATA_FORMATS.md) | Registry, TIFF, ROI, structured outcomes, provenance, and export contracts |
| [Testing strategy](docs/TESTING_STRATEGY.md) | Scientific tests, workflow and interface verification, and separate pilot benchmarks |
| [Implementation plan](docs/IMPLEMENTATION_PLAN.md) | Engine-first milestones, acceptance criteria, and research activities |
| [Decision log](docs/DECISION_LOG.md) | Agreed and provisional decisions with rationale |
| [Thesis outline](docs/THESIS_OUTLINE.md) | Proposed chapters and remaining work |
| [References](docs/REFERENCES.md) | Verified sources and references requiring further verification |
| [Glossary](docs/GLOSSARY.md) | Astronomy, measurement, statistics, and software terms |
| [Open questions](docs/OPEN_QUESTIONS.md) | Pending approvals, missing information, and dependencies |

## Development setup

Install Python 3.12, Git, and uv. From the project root, run:

```powershell
uv sync --locked
```

uv creates the isolated `.venv` environment and installs the package in editable mode with its locked development dependencies. For a core-only environment, use `uv sync --locked --no-dev`. Verify the installed domain with `uv run --no-sync python -I -c "import astronomical_frame_selection.domain"`.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Run `uv run ruff format .` to apply formatting. The repository-level tests cover the domain records, installed package import and [version-1 registry](docs/DATA_FORMATS.md#implemented-version-1). To inspect a registry from Python:

```python
from pathlib import Path
from astronomical_frame_selection.storage.registry import (
    inspect_recording,
    read_registry,
    resolve_scope,
)

registry = read_registry(Path("study.json"))
for recording in resolve_scope(registry, all_recordings=True):
    for finding in inspect_recording(registry, recording):
        print(recording.id, finding.reason, [s.source_path for s in finding.sources])
```

See [project status](PROJECT_STATUS.md) for verified milestones.

For TIFF geometry and stored ROI verification, call `inspect_recording_inputs(registry, recording)` from `astronomical_frame_selection.storage.inspection`. To load one stack, call `decode_tiff(stack.path)` from `astronomical_frame_selection.storage.tiff`. It returns a read-only unsigned 16-bit NumPy array indexed by row, column and RGB channel. See the [TIFF and ROI contract](docs/DATA_FORMATS.md#tiff-and-roi) for the manual review fields and error codes.

For single-recording or batch measurement, call `analyze` from `astronomical_frame_selection.workflow` with the registry path, metric catalog and selected implementations. See the [M05 workflow contract](docs/DATA_FORMATS.md#recording-and-batch-results-m05) for selection, progress, cancellation and result fields.

To save the same analysis and reopen its evidence, use the Python API with the metric catalog and selections supplied to `analyze`.

```python
from astronomical_frame_selection.runs import analyze_and_save, read_run

directory = analyze_and_save(
    registry_path, catalog, selections, pareto=pareto, output_root=Path("results")
)
saved = read_run(directory)
print(saved["status"], saved["artifacts"])
```

The [saved-run contract](docs/DATA_FORMATS.md#saved-run-format-1-m07) describes the JSON snapshot, CSV tables, figures and cancellation behavior. Scientific metric settings await the pilot.

Keep raw research files in an ignored location such as `data/raw/` and generated experiment results in `results/`. Use these locations for large images in formats such as PNG that Git does not ignore by extension.
