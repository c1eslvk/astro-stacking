# Implementation plan

Implement and verify the engine and CLI before building the desktop interface. Each milestone below produces a testable increment. The [architecture](ARCHITECTURE.md), [data contracts](DATA_FORMATS.md), and [testing strategy](TESTING_STRATEGY.md) guide the work. Use test-only metric functions or known numerical fixtures to validate infrastructure before approving research metrics.

## Software milestones

### M01 — Installable package and domain records

- **Objective and dependencies.** Establish the package boundary using the existing Python 3.12 and uv setup.
- **Tasks and deliverables.** Configure the single `src/` package. Add `domain.py` with initially needed identifiers, outcomes, findings and eligibility records. Create repository-level tests as functionality is added.
- **Acceptance and required tests.** Import the installed domain in a core environment. Test finite values, valid zero, unavailable outcomes and identification. Verify the core does not need GUI state or packages.
- **References.** [Components](ARCHITECTURE.md#components-and-dependencies), [structured data](DATA_FORMATS.md#metrics-findings-and-eligibility).

### M02 — Registry input and inspection

- **Objective and dependencies.** Convert structured input into domain records after M01.
- **Tasks and deliverables.** Choose field names and format-version behavior. Implement JSON parsing, duplicate-key diagnostics, registry-relative paths, expected versus actual variants, scope resolution, and findings for missing or duplicate variants.
- **Acceptance and required tests.** Read a minimal registry independently of working directory. Report malformed data and ambiguous selectors. Preserve both sources on a duplicate percentage. Test role-specific expected percentages and explicit missing metadata.
- **References.** [Registry contract](DATA_FORMATS.md#experiment-registry), [protocol](EXPERIMENT_PROTOCOL.md).

### M03 — TIFF decoding and ROI checks

- **Objective and dependencies.** Provide trustworthy pixel and ROI inputs using M01–M02.
- **Tasks and deliverables.** Inspect the agreed TIFF profile with `tifffile`, decode exact RGB NumPy arrays on demand, validate per-recording geometry, and validate rectangle bounds and the recorded manual verification scope.
- **Acceptance and required tests.** Verify exact non-square RGB fixtures, correct axes and bit depth, both extensions, unsupported profiles, partial decoding failures, compatible and incompatible dimensions, invalid bounds, and review invalidation after ROI or stack changes. A GUI is unnecessary for testing stored verification.
- **References.** [TIFF and ROI](DATA_FORMATS.md#tiff-and-roi), [real-file tests](TESTING_STRATEGY.md#real-file-integration-tests).

### M04 — Metric execution for an individual stack

- **Objective and dependencies.** Make independent stack measurement work with M01 and the input contract from M03.
- **Tasks and deliverables.** Implement the function catalog, parameter resolution and checks, explicit numeric conversion conventions, and typed outcomes. Use test functions to prove the contract, including more than one implementation of an outcome.
- **Acceptance and required tests.** Execute with synthetic arrays and real decoded pixels. Verify overflow prevention, exact ROI inputs, per-ROI identity, preserved samples, finite outcomes, and localized known failures. Invalid metric configuration prevents measurement.
- **References.** [Metric contract](ARCHITECTURE.md#metric-contract-and-analysis), [unit tests](TESTING_STRATEGY.md#scientific-unit-tests).

### M05 — Recording and batch workflow

- **Objective and dependencies.** Execute deterministic inspect → measure → compare using M02–M04.
- **Tasks and deliverables.** Snapshot resolved input settings, loop over one recording at a time, load each usable image once for measurement, and release arrays. Add paired comparisons and analysis-purpose eligibility. Provide the shared progress and cancellation boundary.
- **Acceptance and required tests.** Compare complete and incomplete recordings through one path. Confirm reference order independence, continued processing after a known failure, structured omissions, and preservation of finished metrics after checkpoint cancellation. Inject an unexpected exception to verify failure propagation.
- **References.** [Workflow](ARCHITECTURE.md#metric-contract-and-analysis), [incomplete sets](EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions).

### M06 — Descriptive and Pareto summaries

- **Objective and dependencies.** Aggregate structured recording results from M05 using confirmed methodology.
- **Tasks and deliverables.** Implement paired session medians, object-level retained session evidence, counts and exclusions, pairwise recording Pareto, and session recurrence. Keep pending dispersion, agreement and near-zero rules out of main-study behavior until approved.
- **Acceptance and required tests.** Check hand-derived paired examples, unequal session counts, separate roles and auxiliary results, exact ties, unrounded comparisons, missing criteria, and zero eligible denominator.
- **References.** [Research methodology](RESEARCH_METHODOLOGY.md), [unit tests](TESTING_STRATEGY.md#scientific-unit-tests).

### M07 — Saved runs, diagnostics, and exports

- **Objective and dependencies.** Persist and reopen results from M05–M06.
- **Tasks and deliverables.** Finalize schemas and plotting selection. Implement unique run directories, long-form CSVs, PNG and vector PDF, snapshot and hashes, `run.log`, artifact publication, and a reader for saved runs. Carry complete, failed and cancelled states.
- **Acceptance and required tests.** Round-trip values and missing statuses. Check consistent figures, immutable historical context, reproducibility fields, input hashes, partial output on cancellation, prior run preservation, and required-export failure. Batch summaries require a fully processed selection.
- **References.** [Export contracts](DATA_FORMATS.md#run-directory-and-exports), [publication behavior](ARCHITECTURE.md#background-work-and-operational-errors).

### M08 — Working CLI

- **Objective and dependencies.** Deliver an independently usable analytical entry point after M05–M07.
- **Tasks and deliverables.** Add `afs validate` and `afs analyze`, shared selectors, output-root handling, terminal progress, Ctrl+C and documented exit codes. Wire pilot candidates only as needed for actual pilot evaluation.
- **Acceptance and required tests.** Run the normal CLI against real-file synthetic fixtures with and without localized failures. Assert usage and failure codes, Ctrl+C, stdout run path, stderr diagnostics, and validation without a run directory. Core installation works without Qt.
- **References.** [Interfaces](ARCHITECTURE.md#interfaces), [interface tests](TESTING_STRATEGY.md#interface-and-release-tests).

### M09 — Desktop stack review and ROI

- **Objective and dependencies.** Implement the desktop review workflow after the engine and CLI work through M08.
- **Tasks and deliverables.** Add the GUI extra, `afs-gui`, main window, registry navigation, linked previews, rectangle overlays and editor, and explicit ROI save and manual verification actions.
- **Acceptance and required tests.** Load active previews only. Map a known rectangle correctly after zoom and pan. Verify linked magnification and display settings, persisted ROI, review invalidation, and unchanged measurement pixels.
- **References.** [Desktop design](ARCHITECTURE.md#interfaces), [ROI contract](DATA_FORMATS.md#tiff-and-roi).

### M10 — Desktop execution and results

- **Objective and dependencies.** Complete the desktop workflow with M07–M09.
- **Tasks and deliverables.** Wire shared validation and analysis to one Qt worker, relay progress, support cooperative cancellation, and browse saved CLI and GUI results with shared plots and exports.
- **Acceptance and required tests.** Check responsiveness, cancellation request and final state, historical run browsing and CLI/GUI measurement and eligibility equivalence.
- **References.** [Background processing](ARCHITECTURE.md#background-work-and-operational-errors), [GUI tests](TESTING_STRATEGY.md#interface-and-release-tests).

### M11 — Versioned Windows release

- **Objective and dependencies.** Verify a versioned source release from M08 and M10. The CLI-only pilot can use an earlier identifiable source revision.
- **Tasks and deliverables.** Document locked CLI and GUI installation, retain the source revision and lock, and verify launchers in fresh Windows environments. If a standalone download is required, build and verify a portable one-folder release with equivalent provenance.
- **Acceptance and required tests.** Analyze synthetic data without Qt in the CLI installation. Launch the desktop installation and open the CLI run. Check dataset paths from a different working directory and record the verification outcomes.
- **References.** [Distribution](ARCHITECTURE.md#persistence-reproducibility-and-distribution), [release tests](TESTING_STRATEGY.md#interface-and-release-tests).

## Pilot-study activities

1. Use the two [approved planetary pilot recordings](PILOT_STUDY.md). After feasibility review, prepare six variants per recording and document acquisition, technical eligibility and processing. This can proceed alongside the infrastructure milestones.
2. Use M03–M08 as available to check TIFF compatibility, geometry, ROI suitability, and independently testable candidate metrics. Run controlled perturbations and keep their evidence separate from main results.
3. Measure sequential runtime, peak memory, TIFF hashing cost, and actual dimensions. Verify GUI responsiveness and cancellation after M10. Use observed performance to decide whether any architecture change is justified.
4. Approve the methodology, metrics, parameters, ROI rules, main percentages and summary conventions with the author before main analysis. Record approvals and add corresponding regression cases. Consult the supervisor if formal inference is pursued.

See the [pilot study](PILOT_STUDY.md) and [open questions](OPEN_QUESTIONS.md) for evidence and approval requirements.

## Main-study activities

1. Freeze the approved protocol, code and environment identity and analysis configuration. Verify the main registry and stacks and review saved ROI before comparative results.
2. Run the approved analyses with main datasets and preserve artifacts, findings and auxiliary results. Record full-dataset performance when available.
3. Prepare the thesis tables and figures from saved runs. Interpret findings within the study's object, recording, session and workflow limits, with missingness and counts visible. See the [experiment protocol](EXPERIMENT_PROTOCOL.md), [methodology](RESEARCH_METHODOLOGY.md), and [thesis outline](THESIS_OUTLINE.md).
