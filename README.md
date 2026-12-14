# Astronomical Frame Selection

Master’s thesis topic

> Analiza wpływu metod i parametrów selekcji klatek na jakość obrazów astronomicznych uzyskiwanych metodą stackowania

## Project documentation

| Document | Contents |
| --- | --- |
| [Windows installation](docs/WINDOWS_INSTALL.md) | Locked CLI and desktop installation from the versioned source ZIP |
| [Windows release record](docs/WINDOWS_RELEASE.md) | Version 0.1.0 at `0a2c226`, archive checksums, rebuild procedure and fresh-install verification |
| [Project overview](docs/PROJECT_OVERVIEW.md) | Thesis objectives, scope, limitations, and deliverables |
| [Requirements](docs/REQUIREMENTS.md) | Application behavior, validation, interfaces, exports, and performance |
| [Research methodology](docs/RESEARCH_METHODOLOGY.md) | Hypotheses, design, measurement, and analysis |
| [Experiment protocol](docs/EXPERIMENT_PROTOCOL.md) | Acquisition, processing, registry, ROI, and reproducibility |
| [Pilot study](docs/PILOT_STUDY.md) | Pilot dataset, metric validation, benchmarks, and approval criteria |
| [Pilot readiness](docs/PILOT_READINESS.md) | Intake checklist, empty registry, recording worksheet and decisions by stage |
| [Pilot intake](docs/PILOT_INTAKE.md) | Recording inventory, installed tools, historical processing and source status |
| [Pilot feasibility](docs/PILOT_FEASIBILITY.md) | Drift eligibility, conversion probes, operator steps and outstanding checks |
| [Project handover](docs/PROJECT_HANDOVER.md) | Verified release, local evidence and next decisions before stack generation |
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

Run `uv run ruff format .` to apply formatting.

## Desktop stack review

Install the optional desktop dependencies and open a version-1 JSON registry. Omit the path to choose a file in the window.

```powershell
uv sync --locked --extra gui
uv run --no-sync afs-gui path/to/experiment.json
uv run --no-sync pytest -m gui
```

1. Select a recording or stack in the experiment tree. Check the findings and ROI basis. The initial basis for a new selection defaults to a supported 100% stack when available. Choose an available alternative for an incomplete set.
2. Enable **Compare** and choose the stacks above the previews. Both panes share zoom, center and display gain. Use the wheel to zoom, right drag to pan and **Fit** to recenter.
3. Left drag adds a detail rectangle. The first rectangle sets the basis to the stack you drew on. If you draw on another stack later, confirm the change of basis for the whole selection or cancel the new rectangle. Select a row to change its purpose or integer coordinates. Cyan marks detail, amber marks on-object noise and magenta marks background noise.
4. **Save pending** writes the selection and clears its prior verification. To delete a saved selection, remove every region, choose **Clear saved ROI** and confirm. Cancelling leaves the file unchanged.
5. To verify, bring all current rectangles into view together on each supported stack. Use **Fit** if the displayed count stops advancing. Check object position, scale and coverage, then confirm **Verify and save**. Editing the selection or changing its basis restarts the display count.

All three save actions update the registry in place. Keep other editors closed while saving. TIFFs remain read-only.

See the [review contract](docs/DATA_FORMATS.md#tiff-and-roi) for invalidation and subset rules.

## Desktop execution and results

1. In **Stack review**, select the recording and save or discard any ROI edits. Reopen the registry if it has changed on disk.
2. In **Validate and analyze**, choose the current recording or all recordings. For a valid empty registry, only **All recordings** is available for execution. **Validate** inspects the registry, TIFF headers, geometry and stored reviews. It leaves the output folder untouched.
3. Choose an output folder (default `results/` under the working directory) and select **Analyze and save**. The GUI and CLI use the same [diagnostic red-channel means](docs/DATA_FORMATS.md#cli-diagnostics-m08). Scientific metrics and front criteria await pilot approval.
4. The progress bar refers to the current stage. **Cancel** requests a stop at a checkpoint. Wait for the final status before closing. A cancelled analysis can contain measurements and only some of the exports. **View saved run** opens the finished or cancelled analysis.
5. To reopen a historical CLI or desktop run, use **Saved runs** even without a registry. Choose **Browse output folder** and select a run ID, or open its `run.json`. Check the status, findings and saved inputs. Select a table and filter by ID, metric or reason. Pareto rows appear only when the saved run includes front membership.
6. **Figures** shows saved PNG pages. Use **Fit** or **1:1** and drag to pan. Select a published CSV, PNG or PDF below the tabs and copy it to a separate folder. The browser refuses to write into a run directory or overwrite a file.

Changing the registry, recording, ROI, scope or output folder resets the execution status and **View saved run** shortcut. Existing runs remain available under **Saved runs**.

The browser checks new exports against the SHA-256 values in their snapshot before preview or copy. Missing or mismatched files leave the saved tables accessible. Older snapshots have no checksums. The browser checks their CSV headers, row counts and run IDs and flags their figures as unverified.

## Command line

The core installation provides `afs`. From the project root, run these commands against your [version-1 registry](docs/DATA_FORMATS.md#implemented-version-1). Replace the example paths and identifiers with those in your study.

```powershell
uv run --no-sync afs validate --registry experiment.json --all
uv run --no-sync afs analyze --registry experiment.json --recording saturn-pilot-01
uv run --no-sync afs analyze --registry experiment.json --recording moon s1 r1 --output-root "my runs"
uv run --no-sync afs analyze --registry experiment.json --all --output-root results
```

Choose `--all` or `--recording` with either one unique local ID or three IDs in object, session, recording order. Relative TIFF paths start at the registry directory. Relative output roots start at the working directory and default to `results/`.

An ID such as `-east` works directly. For IDs beginning with `--` or equal to `-h`, place all other options first and finish with `--recording --` followed by one or three literal IDs. The second example selects a recording named `--all`.

```powershell
uv run --no-sync afs validate --registry experiment.json --recording moon s1 -east
uv run --no-sync afs analyze --registry experiment.json --output-root "wyniki-Łódź" --recording -- moon s1 --all
```

Read redirected stdout and stderr as UTF-8. On Windows, supply ordinary paths for long registry, TIFF and output locations. The application adds extended-length prefixes internally for file access.

`validate` reports registry findings, file presence, TIFF headers, geometry and saved region verification without creating a run. Pixel decoding happens during `analyze`, which repeats inspection and saves [format-1 results](docs/DATA_FORMATS.md#saved-run-format-1-m07). Analysis writes the absolute directory path to stdout and sends progress, findings and termination details to stderr.

**M08 uses diagnostic measurements only.** The CLI computes the arithmetic mean of the stored red samples for each usable stack and each verified detail rectangle. These values exercise the pipeline. Scientific quality metrics and Pareto criteria await pilot approval. See [diagnostic definitions](docs/DATA_FORMATS.md#cli-diagnostics-m08).

| Exit | Meaning |
|---|---|
| 0 | Completed, possibly with local findings or exclusions |
| 1 | Operational failure, such as an unreadable registry or output failure |
| 2 | Invalid arguments or an unknown or ambiguous recording |
| 130 | Ctrl+C stopped the operation at a checkpoint. Analysis prints the saved partial directory when publication succeeds. |

## Python API

To inspect a registry from Python:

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
