# Application requirements

## Status

The requirements below are confirmed unless marked **provisional** or **optional**. Acceptance criteria describe intended behavior. Numerical performance limits and metric definitions will be approved after the pilot.

See the [software architecture decisions](DECISION_LOG.md#software-architecture) for the rationale behind the technical choices.

## Inputs and validation

| ID | Requirement and acceptance criterion |
| --- | --- |
| FR-01 | Load a manually maintained JSON experiment registry and allow browsing of objects, sessions, recordings, and stacks. The [protocol](EXPERIMENT_PROTOCOL.md) lists the required information. Report unavailable metadata explicitly. |
| FR-02 | Read unsharpened color TIFF files with .tif or .tiff extensions, including the verified input profile of uncompressed RGB with three unsigned 16-bit channels. Preserve sample precision for analysis. Accept valid image sizes beyond the 448 × 448 example. Display transformations must be independent of measurement values. |
| FR-03 | Validate the recording-to-stack mapping and check file availability, readability, input format, and expected selection percentages. The expected percentages come from experiment configuration. A complete main-study set contains one verified stack per configured percentage and the required reference. Flag conflicts such as duplicate variants instead of choosing one silently. |
| FR-04 | Check image dimensions and support manual verification of object position, scale, and ROI coverage across the stack set. Report failed checks and their impact on eligibility. |
| FR-05 | Let the user mark and save separate detail, on-object noise, and optional background noise ROI. Persist the ROI source stack and show the same overlays when switching among stacks. Apply the saved ROI to the same structures on aligned outputs. Require re-verification before a previously incomplete set joins the main analysis after its 100% stack is restored. |

## Analysis and interfaces

| ID | Requirement and acceptance criterion |
| --- | --- |
| FR-06 | Run the approved metrics and their configured parameters on one recording or the whole dataset. Retain the absolute metric values and compute within-recording changes against the 100% stack when the comparison is valid. Support supplementary color stability relative to 100%. |
| FR-07 | Use a shared analysis and validation engine for CLI batch runs and the desktop GUI. Given the same inputs and configuration, both entry points apply the same methodology and produce equivalent measurements and eligibility decisions. The engine and CLI precede the GUI in implementation. |
| FR-08 | Provide a PySide6 desktop workflow for loading the registry, navigating sessions and recording sets, checking completeness, viewing TIFFs, editing and reviewing ROI, launching analysis, browsing results and plots, and exporting results. The registry remains manually editable. |
| FR-09 | Show two stacks side by side using identical image scale, magnification, and display settings. Avoid independent automatic color or display adjustments in comparative views. |
| FR-10 | Present results by recording (metrics versus percentage and changes from 100%), by object and session (trends and dispersion), and as sharpness versus on-object noise (labeled variants, front membership, and session-level recurrence). |

## Export and failure handling

| ID | Requirement and acceptance criterion |
| --- | --- |
| FR-11 | Export CSV measurements, statuses, and analysis results. Include object, session and recording IDs, stack or selection percentage, metric value and unit, and explicit missing-value status where applicable. Use PNG for plots intended for preview or presentation and vector PDF for thesis figures. Include readable labels, units, legends, and the number of applicable observations where relevant. |
| FR-12 | Export a JSON run record containing the resolved configuration, analysis application version, and validation results. Preserve enough identifiers and settings to trace exports to their source images and ROI. |
| FR-13 | Continue processing valid data after recoverable file, recording, or metric errors. Preserve other valid metrics if one metric fails. Log reasons for omissions and summarize warnings, errors, and exclusions. A missing value is never replaced with zero. |
| FR-14 | Allow auxiliary absolute measurements on valid but incomplete sets under the [protocol](EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions). If 100% is missing, omit reference-relative values. Include only complete, verified recording sets in the main comparison and aggregate Pareto analysis. Pareto additionally requires both of its metrics at every configured percentage. |

## Non-functional requirements

- **Scientific integrity.** Preserve original inputs and write derived data and exports separately. Keep numerical operations on analysis data distinct from display operations. Use one consistent color-processing procedure across comparable stacks.
- **Traceability.** Associate results with source and stack identifiers, software versions, settings, ROI, and deviations. Identical configured inputs must be suitable for a repeatable rerun.
- **Responsiveness and cancellation.** Keep the GUI responsive, show progress, support safe cancellation, and record elapsed analysis time. Use an explicit cancelled status and clearly marked partial outputs, preserving prior runs. Follow the [agreed publication policy](ARCHITECTURE.md#background-work-and-operational-errors).
- **Memory and platform.** Load on demand and process sequentially on CPU without retaining the whole dataset in memory. Support Windows as the primary platform and avoid unnecessary OS-specific dependencies. Enable measurement of peak memory in performance tests.
- **Performance targets (provisional).** Aim for roughly a dozen or so seconds at most for analysis of one recording and a few minutes for a full dataset. These are working targets for the analysis of finished TIFFs. The hardware, input sizes, measured timings, and any final targets belong in the [pilot record](PILOT_STUDY.md).

## Optional features

Automatic log import, GUI editing of the registry, XLSX and SVG export, a consolidated report, extra TIFF variants, automated ROI selection, and Python-based post-stack registration. Registration depends on demonstrated need and a review of its effects on measurement. See [Open questions](OPEN_QUESTIONS.md) for decisions that still require approval.
