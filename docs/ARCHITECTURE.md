# Software architecture

This document records the approved design for the local thesis application. It describes intended behavior. The [requirements](REQUIREMENTS.md) and [experiment protocol](EXPERIMENT_PROTOCOL.md) govern scientific scope, and [the decision log](DECISION_LOG.md#software-architecture) records architecture agreements and the provisional technical choices they resolve. See [data contracts](DATA_FORMATS.md), [testing](TESTING_STRATEGY.md), and [implementation milestones](IMPLEMENTATION_PLAN.md).

## Objectives and constraints

The application evaluates unsharpened TIFF stacks produced externally by PIPP and AutoStakkert!. It studies retained percentage under one fixed method for the Moon, Jupiter, and Saturn. Scientific priorities are sample preservation, verified sampling geometry, paired comparisons, visible missingness, and reproducible runs. The application treats source observations and TIFFs as read-only and writes results separately. ROI edits are deliberate metadata edits to the registry.

Use one local Python 3.12 project on Windows with minimal platform coupling. Implement the analytical engine and CLI first. Use sequential CPU processing and on-demand images to bound memory. A single developer should be able to trace a result from the entry point through execution and calculation to the originating stack and ROI. Measure actual limits during the pilot.

## Components and dependencies

Both entry points directly invoke the shared Python workflow. A stack is the unit of measurement, a recording is the unit of comparative analysis, sessions and objects are aggregation levels, and reporting uses the resulting experiment data.

```mermaid
flowchart TD
    CLI["afs CLI"] --> Workflow["Shared workflow"]
    GUI["afs-gui desktop"] --> Workflow
    Workflow --> Storage["Registry, TIFF and run storage"]
    Workflow --> Analysis["Metrics, comparisons and aggregation"]
    Workflow --> Reporting["Tables, figures and exports"]
    Storage --> Domain["Shared domain types"]
    Analysis --> Domain
    Reporting --> Domain
    CLI --> Domain
    GUI --> Domain
```

Use one installable package, `src/astronomical_frame_selection/`, with repository-level `tests/`. Introduce modules as their functionality is implemented. Direction of arrows above is toward a dependency.

| Location | Responsibility |
| --- | --- |
| `domain.py` | Typed dataclasses, immutable where practical, and enums for identities, ROI, findings, measurements, and eligibility. Split this module when size or distinct responsibilities justify it. |
| `analysis/` | Explicit-input scientific functions for stack metrics, paired comparisons, eligibility, descriptive statistics, and Pareto membership. |
| `storage/` | File reading, structural validation, serialization, and persistence. Translate known I/O and decoding problems into structured findings at the appropriate boundary. |
| `workflow.py` | Shared validation and analysis operations, orchestration, diagnostics, progress, cancellation, and array lifetimes. |
| `reporting/` | Experiment-level tables and figures drawn from structured results. Scientific calculations and eligibility come from analysis. |
| `cli.py`, `gui/` | Thin argument and presentation adapters. The GUI owns viewer state and Qt workers. |

Keep the domain independent of serialization, validator libraries, and interface frameworks. Analysis depends on supplied pixels, ROI and parameters or on structured numerical results, with file operations owned by storage. Avoid circular imports, class hierarchies for ordinary records, and interfaces with a single trivial purpose.

## Technologies

Python 3.12, NumPy for pixel arrays and numerical operations, `tifffile` for header inspection and exact decoding, `argparse` for the CLI, PySide6 with Qt Widgets for the GUI, and standard-library `logging` for diagnostics. Keep pytest and Ruff as development tools and use uv for environment resolution. Add scientific libraries when a concrete candidate calculation needs them. M07 uses Matplotlib to render PNG and vector PDF from one figure without a GUI. [Saved runs](DATA_FORMATS.md#saved-run-format-1-m07) use the shared workflow and standard-library JSON and CSV writers.

## Registry, images, and ROI

The hand-maintained JSON registry orders objects, sessions, recordings, and actual stack entries. Dataset-role settings specify expected percentages independently of actual entries. Reject duplicate JSON field names; retain duplicate stack entries long enough to report each conflicting source. Resolve dataset paths from the registry directory. Snapshot the effective run inputs before measurement so mid-run registry edits cannot change the run.

A supported TIFF is a single uncompressed RGB image with three unsigned 16-bit samples per pixel and valid dimensions. The loader returns read-only where practical NumPy `uint16` pixels with shape `(height, width, 3)` and indexing `[y, x, channel]` in RGB order. Preserve sample values exactly. Shape compatibility is a recording-level check, separate from TIFF support and pixel decoding. Automatic normalization, color correction, cropping, rescaling, downsampling, and bit-depth reduction are outside the loader contract.

Use integer, axis-aligned source-pixel rectangles for pilot ROI. Each recording holds a list of region IDs, purposes, and geometry, with the basis stack and source dimensions recorded for the selection. Check bounds without clipping. Select regions before inspecting comparative metric results. Manual review verifies corresponding structures across stacks, including position and scale. Scope the verification to the ROI definition and reviewed stack set. ROI edits, changed stack sets, and restoration of a missing 100% stack require renewed review for the affected comparison. A different available stack may serve as the ROI basis for an incomplete set under the [protocol](EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions).

## Metric contract and analysis

Use ordinary functions in an explicit catalog. A stable implementation ID identifies the callable and its definition, scientific outcome, input requirements, and parameter validation. Multiple implementations may target the same outcome during the pilot. Validate selected IDs and resolve defaults once at run preparation. Each function accepts pixels, applicable ROI in source coordinates, and explicit parameters. Convert to a suitable numerical type before arithmetic that could overflow, underflow, or lose precision. Prefer converting the required ROI when sufficient. Document and test filter boundaries and surrounding context when used.

An outcome carries the applicable recording, stack, metric, optional region, unit, value or unavailability, and reason. A successful value is finite and may be zero. Keep region-level values when produced and identify any rule used to derive a stack summary. Keep availability distinct from the recording's scientific eligibility by analysis purpose. Record the exact implementations and effective parameters used, including the two chosen Pareto inputs.

```mermaid
flowchart LR
    Inputs["Registry and invocation"] --> Prepare["Resolve and validate run configuration"]
    Prepare --> Inspect["Inspect one recording"]
    TIFF["TIFF headers and pixels"] --> Inspect
    Inspect --> Measure["Decode one stack and measure applicable metrics"]
    Measure --> Release["Keep outcomes and release pixels"]
    Release -->|"Next usable stack"| Measure
    Release --> Compare["Compare recording and decide eligibility"]
    Compare -->|"Next recording"| Inspect
    Compare -->|"Selection processed"| Aggregate["Summarize selected recordings"]
    Aggregate --> Export["Write structured results, figures and run snapshot"]
```

Perform run-wide configuration validation, then inspect, measure, and compare each recording in deterministic order. Inspect the expected variants, file availability, header profile, dimensions, and ROI verification. Decode each usable stack once on the normal measurement path, run applicable metrics against the same array, then release the pixels. Later comparisons use stored values and work independently of the position of the 100% stack in traversal order. Standalone validation reuses inspection and identifies the scope of its checks. A successful header check cannot establish pixel readability or ROI correspondence.

Use separately testable recording, session, and object functions. Calculate each recording's valid change from its own 100% reference. Within each session use the planned median of paired changes by percentage and metric configuration, carrying contributing counts. Show each session's summaries at object level and preserve the distinction between recording and session counts. Keep pilot and main results separate and retain auxiliary measurements and exclusions. See [research methodology](RESEARCH_METHODOLOGY.md) for the controls on interpretation.

Within an eligible complete, verified recording, use direct pairwise dominance checks on unrounded finite values. Maximize detail sharpness and minimize on-object noise. Dominance requires at least one strict improvement and no worse value in the other criterion. Exact equal pairs can both be non-dominated. A missing required criterion at any configured percentage prevents computation of the full front. For each percentage, session recurrence is the count of eligible recordings placing it on the front divided by recordings eligible for a full front. Report exclusions and underlying magnitudes. With a zero denominator, recurrence is unavailable. The cross-session agreement statistic remains open.

## Interfaces

**CLI.** Use `afs validate` and `afs analyze` with a required registry path and a choice of `--recording` or `--all`. Resolve an ambiguous recording selector before measurement. Full scope preserves dataset roles. Analyze performs its own validation. Standalone validation prints a concise inspection summary and creates no run directory. During analysis reserve stdout for the published run path and use stderr for progress and diagnostics. Exit codes are 0 for completion, 1 for operational failure, 2 for usage errors, and 130 for cancellation. Scientific findings and exclusions can accompany successful completion. Print the partial run path on cancellation when successfully saved.

The installed M08 command accepts `--registry` and exactly one scope. Supply `--recording ID` for a unique local recording or `--recording OBJECT SESSION ID` for a scoped identity. With `--recording --`, the remaining one or three tokens are literal identifiers, including option names. Unknown and ambiguous selections are usage errors. Unreadable and malformed registries are operational failures. Analysis accepts `--output-root` and uses the [diagnostic measurements](DATA_FORMATS.md#cli-diagnostics-m08) pending the pilot. Redirected streams use UTF-8 so a caller can recover the published directory and diagnostic text across Windows code pages.

```powershell
afs validate --registry experiment.json --all
afs analyze --registry experiment.json --recording saturn-pilot-01
afs analyze --registry experiment.json --all --output-root results
```

**Desktop (M09).** One Qt Widgets window navigates object → session → recording → stack. The [review controls](../README.md#desktop-stack-review) share the recording inspection and TIFF decoder with the engine. Inspection fingerprints supported files for the selected recording. Only active panes decode pixels. Each pane paints a separate RGB8 buffer with per-channel display value `round(min(255, gain × sample / 257))` for unsigned RGB16 input. Both panes use one gain, magnification and source-pixel center. A single Qt transform maps image edges and overlays to each widget. Its inverse maps drag endpoints to the nearest bounded source edges. This keeps the editor and display in the same coordinate system without a separate scene model.

**Desktop execution and results (M10).** The [execution tab](../src/astronomical_frame_selection/gui/execution.py) passes a scoped recording ID or the full registry selection to the same validation iterator and diagnostic analysis function as the CLI. Only the single-recording mode requires an active recording. The GUI supplies the digest of the registry loaded for review. The workflow compares that digest with the bytes parsed for this invocation. An unsaved edit blocks launch, and an external registry change requires reopening. A failed analysis may already have reserved a directory and written failure evidence.

Changing the loaded registry, selected recording, ROI, execution scope or output folder clears the previous status, progress, log display and direct run shortcut. The history browser retains independent access to saved evidence. It checks the bytes used for each preview or copy against the [export inventory](DATA_FORMATS.md#saved-run-format-1-m07) and refuses copy destinations containing run manifests or logs, including their temporary files.

One Qt worker emits stage progress and completed inspection reports. The GUI thread owns all widgets. It disables review, history browsing and concurrent launches while work is active. Closing is deferred until the worker stops and the user closes again. Cancellation sets the shared event. Analysis reports the status read from the finalized snapshot, including when a request arrives too late to interrupt completion.

The [saved-run browser](../src/astronomical_frame_selection/gui/results.py) uses `read_run` and the existing table schema. It displays the selected run's settings, evidence, comparisons, eligibility, session and object summaries, Pareto rows and published figures independently of live inputs. It copies selected exports without recomputing them. Opening snapshots, loading individual figure previews, copying exports and interactive stack review remain synchronous.

## Background work and operational errors

Use one active GUI worker on a `QThread` for long validation or analysis. Send progress and completion signals to the GUI thread, which owns widgets. The CLI calls the workflow directly. The shared boundary uses an ordinary Python progress callback and cooperative cancellation flag. Include stage, active recording, stack or metric when applicable, and completed and total counts when known. Emit progress at useful work boundaries. Time estimates and weighted percentages can wait for evidence of need.

The Cancel action and CLI Ctrl+C set the flag while work is in flight. Check before the next stack or metric and between later comparison, aggregation, and export stages. A decode or library call may have to return first. The GUI distinguishes a cancellation request from a stopped worker with saved status. Preserve finished metric outcomes and completed eligible comparisons, record where work stopped, and distinguish unattempted work from failures. Generate batch summaries only once all selected recordings have been processed. Keep earlier run directories. Publish each artifact only after writing it completely and finalize run status last.

Invalid run configuration stops measurement. Recognized local file, ROI, or numerical failures yield the narrowest applicable finding and preserve unaffected work. Unexpected exceptions stop the run visibly, with a traceback and any finished outputs that can be saved. A required export failure prevents successful run completion. Use a readable `run.log` per analysis run, with timestamp, severity, operation, and applicable IDs. Log start, finish, known operational failures, cancellation, and fatal errors. Keep progress lightweight and scientific status in the structured results. If a run directory cannot be written, present diagnostics directly in the GUI or on stderr.

## Persistence, reproducibility, and distribution

Use a unique run directory under a configurable output root, defaulting to `results/`. Use a readable UTC timestamp and unique suffix as the shared run ID. Long-form CSVs preserve unrounded values, structured missingness, grouping and counts. Use the same plotting functions and structured data for PNG and vector PDF, with labels, units and relevant counts. `run.json` snapshots effective inputs and configuration, ROI and verification, findings, status, provenance, and completed artifacts. See [data formats](DATA_FORMATS.md#run-directory-and-exports).

Record application and runtime versions, relevant installed packages, OS and architecture, source commit and worktree state when available, and lockfile digest when available. Hash registry content read by the run and TIFFs used for measurement. Record seed, generator and parameters when a pilot step uses randomness. Use an identifiable clean revision or an archived build associated with that revision for the main study. Preserve the actual inputs separately so their hashes can later verify them.

Maintain one version-controlled `uv.lock`, with core runtime dependencies, a PySide6 GUI extra, and development tools in separate groups. Update dependencies deliberately and verify relevant regressions. Use a versioned source release with locked CLI and desktop installation. Register `afs` as a console entry point and `afs-gui` as a Windows GUI entry point. Verify fresh Windows installations outside the development checkout. A standalone Windows release is conditional on recipient need. If needed, begin with a portable one-folder bundle built from the locked environment and verify the packaged provenance and behavior. Keep the experiment outside the installation.

Use `uv sync --locked --no-dev` for the CLI. The desktop installation adds `--extra gui`. The [M11 source ZIP](WINDOWS_RELEASE.md) pairs the application revision with the lock and a file manifest. The [installation guide](WINDOWS_INSTALL.md) covers separate environments and retaining the release identity with saved analyses outside a Git checkout.

## Limits and open decisions

The design covers local, single-user analysis. Subprocess execution, service APIs, a database, parallel analysis, GPU acceleration, and external metric plugins are outside initial scope. Additional TIFF encodings or ROI shapes depend on pilot evidence. Additional registration, formal inference, broader exports, automatic log import, and full GUI editing of the registry remain conditional or optional under the research documents. Cooperative cancellation latency depends on the active call. Actual lunar TIFF sizes, timings, peak memory, and hashing overhead remain unmeasured. Metric formulas, parameters, working intensity, ROI sampling rules, final main percentages, and quantitative repeatability and dispersion remain open. See [open questions](OPEN_QUESTIONS.md).
