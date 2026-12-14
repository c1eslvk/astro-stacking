# Testing strategy

Use pytest to verify scientific calculations, the shared file-to-result workflow, and the behavior specific to each interface. Run the fast engine, storage, workflow and CLI suite for relevant changes. Mark Qt interaction tests separately and run them for GUI changes and Windows release verification. Ruff remains the project's lint and formatting check. The following cases describe planned tests.

## Scientific unit tests

Use deterministic NumPy arrays with independently calculated expected values. Check integer pixels, IDs, counts, flags and reason codes exactly. Use a justified absolute or relative tolerance for floating-point outputs. Choose test values that expose plausible errors instead of calculating expected values with production code.

| Area | Required cases |
| --- | --- |
| ROI | Exact source-pixel membership on a non-square image, one-pixel and edge-touching rectangles, invalid bounds and dimensions, and explicit verification status. Verify that a modified ROI or stack set requires renewed review. Manual correspondence remains an operator check. |
| Numerical precision | High- and low-end unsigned samples that would wrap on subtraction or overflow on squaring, signed differences, and a valid zero distinct from NaN and infinity. Check working type and operation order using known answers. |
| Metrics | Independent small inputs, parameter validation, missing or unusable ROI, constant inputs and other formula-specific boundaries. Check units, per-ROI identity, aggregation when approved, and any filter boundary or context. Confirm stable IDs and effective settings. |
| Reference comparisons | Pair each tested stack with its own recording's 100% stack regardless of traversal order. Missing, invalid or unreadable reference leaves valid absolute results. Missing metrics affect only their applicable comparisons. |
| Aggregation | Use a hand-worked case where the median of paired changes differs from a difference of medians. Check unequal recording counts across sessions, dataset roles, metric configuration, auxiliary data, exclusions and counts at each level. |
| Pareto | Cover dominance in both directions, trade-offs, exact ties, a difference visible only before display rounding, incomplete sets, missing criteria, and optional metric failure on an otherwise eligible recording. Check numerator and eligible denominator with excluded recordings and unavailable recurrence when the denominator is zero. |

## Real-file integration tests

Build tiny registries and TIFFs in temporary directories. Make the pixel fixtures non-square, with known unequal RGB values and samples above 255. Read through the production loader and verify exact sample preservation, shape, dtype, channel order and coordinate indexing. Use both extensions, plus unreadable or damaged pixel data and unsupported header profiles such as wrong channel count, bit depth, compression or multiple images. Confirm that differing valid dimensions decode successfully and the workflow identifies incompatible geometry separately. Verify that analysis leaves source files and decoded sample values intact.

Exercise registry-relative paths from a different working directory, duplicate JSON field names, duplicate nominal variants with both sources reported, and missing expected variants. Use an incomplete recording plus an unaffected complete recording. Test the wrong metric ID or invalid parameters before measurement, recognized local failures that preserve unaffected work, an injected unexpected error with a traceback, and a required export failure. Read output tables and run metadata back to verify IDs, values, statuses, units and exclusions. Verify consistent PNG and vector PDF data by testing the plotting inputs and representative exported artifacts.

Test cancellation deterministically by setting its flag at a chosen progress checkpoint. Cover cancellation within a recording, between recordings, and during export. Check finished outcomes, missingness versus unattempted work, eligibility of completed comparisons, absence of batch summaries for an unfinished selection, and the inventory of fully published artifacts. Confirm earlier runs remain accessible and the final run state matches the termination path. Use controlled writer failures to exercise publication behavior.

## Interface and release tests

- **CLI.** Invoke the normal entry point to exercise both commands, mutual exclusion and requirement of selectors, ambiguous IDs, output-root handling, usage errors, operational failure, successful completion with exclusions, cancellation, stdout run path, and stderr progress. Confirm standalone validation creates no run directory.
- **Qt.** Exercise drawing a known source rectangle while zoomed or panned, linked view transforms and brightness, switching stacks with the same overlay, verification and save, and historical run browsing. Confirm progress updates leave the GUI responsive and that cancellation requested and cancelled are distinct states. Check measurement inputs remain independent of preview edits.
- **Equivalence.** Analyze the same small registry and configuration through both entry points. Compare numerical values, eligibility, reasons and summaries. Run IDs, timestamps and invocation metadata naturally differ. Open the CLI run in the desktop results view.
- **Reproducibility.** Check repeat runs with the same inputs preserve results and resolved settings. Verify application, runtime and environment fields, registry and TIFF digests, lockfile identity when available, and seed and generator details for stochastic fixtures. Change one TIFF under the same name and check that provenance detects it. Verify saved runs remain interpretable after a registry edit.
- **Installation.** Use fresh Windows environments outside the development checkout to exercise the locked CLI-only and desktop installs. Analyze a synthetic dataset through the CLI without PySide6, then launch the GUI from the desktop install and open that run. If a standalone bundle is needed, repeat the relevant smoke checks in the bundled environment and verify its embedded provenance.

- **Release publication.** Run the [builder regressions](../scripts/test_windows_release.py) in the checkout. Inject interrupted writes and missing or altered members. Require cleanup and immediate retry. Check that a competing build and an existing destination cannot be overwritten. Compare independent builds byte for byte, verify the manifest against the Git payload and repeat installation checks from the rebuilt ZIP.

## Pilot validation and benchmarks

Software regression tests verify the implementation against a defined contract. The [pilot](PILOT_STUDY.md) assesses whether a scientifically plausible metric or workflow is suitable. Use controlled blur, noise, contrast and combined perturbations, with recorded seeds when relevant, as well as dedicated pilot stacks. Treat observed candidate behavior as evidence for approval. Encode independently established expectations and tolerances after the formula and numerical rules are approved.

Check the [pilot workflow](PILOT_FEASIBILITY.md) for detector errors on fully contained targets, frame conservation after adjudication, precision, coverage of rings and hidden exclusions before accepting any reference.

Benchmark one recording and a representative batch on the documented Windows hardware, using sequential CPU analysis. Record image sizes and counts, environment, settings, elapsed time and peak memory. For the current planetary pilot, measure digest overhead, GUI responsiveness and cancellation latency. Label a subset benchmark by its actual size and separately measure the full dataset when available. Timings and peak memory are pilot evidence. Final acceptance limits remain open.
