# Data formats and contracts

The semantics below are **confirmed** unless marked otherwise. Example field names, nesting details below the agreed hierarchy, enum spellings, and artifact filenames other than `run.json` and `run.log` are **illustrative**. Settle the precise schemas during the relevant [implementation milestones](IMPLEMENTATION_PLAN.md). See the [experiment protocol](EXPERIMENT_PROTOCOL.md) for required research metadata.

## Experiment registry

Use one manually maintained UTF-8 JSON registry with a format version, study settings, and an object → observing session → recording → actual stack hierarchy. Record dataset role explicitly. Preserve relationships and stable identifiers in results. If a recording selector matches multiple records, diagnose ambiguity before analysis. Exact ID syntax and uniqueness scope beyond validation of relationships remain implementation decisions.

| Level | Required semantics |
| --- | --- |
| Study settings | Expected percentages by dataset role, with the 100% reference. The pilot uses 5%, 10%, 25%, 50%, 75%, and 100%. The main-study list remains provisional. Resolve the requested metric implementations and parameters before analysis. The exact metric settings layout remains open. |
| Object and session | Object and session identities and their relationship. Keep observing sessions distinct in aggregation and preserve acquisition context. |
| Recording | ID, dataset role, source MOV identifier or path, capture time, equipment and optics, ISO, exposure, FPS, original frame count, and deviations. Associate the PIPP output, input and output counts, version and settings, and AutoStakkert! version, settings, and eligible frame pool. Record the shared ROI selection and verification. |
| Actual stack | Identity, nominal retained percentage, TIFF path or source identifier, actual selected frame count when available, and validation status, deviations or exclusions where applicable. Keep configuration and log references where available. |

Expected variants are independent of actual entries. A missing 25% file must remain detectable even when the actual list has no 25% entry. Preserve list entries until structural checks and percentage uniqueness checks finish. Two actual stacks at the same percentage are a conflict whose findings identify both sources. Reject duplicate field names in JSON objects separately. Keep missing metadata explicit, with a reason where useful, and preserve notes and deviations as fields. Use the actual frame count if available. A nominal percentage alone cannot establish it.

Resolve relative dataset paths against the registry directory independently of process working directory. Retain the logical IDs and original paths for portability. Support for absolute paths, exact path normalization rules, format-version behavior, and the full missing-value representation remain implementation decisions.

## TIFF and ROI

Input supports `.tif` and `.tiff`, one image, no compression, RGB photometric interpretation, three unsigned 16-bit samples per pixel, and valid image dimensions. Decode exact samples into `uint16` pixels with shape `(height, width, 3)` and order R, G, B. Treat unsupported profiles, pixel decoding errors, and incompatible recording geometry separately. A 448 × 448 example is documented in the protocol, while the supported profile allows other valid dimensions.

Store ROI as recording-scoped lists with a local region ID and purpose. Detail and on-object noise are distinct purposes; background noise is optional when a suitable area exists. Each pilot rectangle uses integer `x`, `y`, `width`, and `height`. The top-left pixel is `(0, 0)`. The bounds are half-open, corresponding to `pixels[y:y+height, x:x+width]`. Width and height must be positive, and the entire rectangle must fit the applicable source image.

Store the basis stack and its image dimensions with the selection. Manual verification refers to the saved definition and the actual stack set reviewed. The normal basis is the 100% stack. The [incomplete-set protocol](EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions) permits an alternate available basis and defines when review is needed again. The exact encoding of verification revision, stack identity, and verification state remains open.

Illustrative recording fragment with a deliberately absent reference and an unverified ROI selection. All IDs, counts, and geometry are examples.

```json
{
  "recording_id": "saturn-pilot-01",
  "dataset_role": "pilot",
  "stacks": [
    {
      "stack_id": "saturn-pilot-01-p25",
      "retained_percent": 25,
      "path": "stacks/saturn-pilot-01-p25.tif",
      "selected_frame_count": null,
      "missing_reason": "Actual count unavailable in the example log"
    }
  ],
  "roi": {
    "basis_stack_id": "saturn-pilot-01-p25",
    "source_width": 448,
    "source_height": 448,
    "regions": [
      {"region_id": "detail-1", "purpose": "detail", "x": 10, "y": 20, "width": 3, "height": 2}
    ],
    "verification": {"status": "pending", "reviewed_stack_ids": []}
  }
}
```

## Metrics, findings, and eligibility

| Record | Confirmed content and meaning |
| --- | --- |
| Resolved metric configuration | Stable implementation ID, scientific outcome, and effective parameters including defaults. Identify any region aggregation rule and the specific implementations selected for Pareto. |
| Measurement | Recording and stack identity, percentage, metric ID, unit, optional ROI ID, and either a finite numeric value or an unavailable status with reason. Keep any produced per-ROI result. A stack summary identifies its aggregation rule. |
| Reference comparison | Recording, tested stack and reference identity where available, criterion and configuration, and value or reason for omission. Keep valid absolute outcomes when reference comparison is unavailable. |
| Finding | Stable structured reason code, human-readable explanation, and affected scope and IDs. Example concepts include missing file, unsupported profile, decoding failure, duplicate variant, unverified ROI, and non-finite result. Use enums where appropriate. Final code spellings and any category or severity fields remain open. |
| Eligibility | Recording, analysis purpose, eligibility and reasons. A recording may supply valid auxiliary absolute values while being ineligible for a main paired comparison or full Pareto front. Supplementary missingness alone does not disqualify an otherwise eligible front. |

Represent cancellation separately from a failed measurement and identify unattempted work. Metric formulas, parameters and units, ROI counts and aggregation, and the quantitative handling of invalid or near-zero scientific values remain pilot decisions. NaN and infinity are unavailable results. Zero is finite and available when the calculation is valid.

### M01 in-memory records

In [domain.py](../src/astronomical_frame_selection/domain.py), `RecordingId` groups object, session and recording IDs. `StackId` adds a local stack ID. Identity comparisons include the full parent context. Labels must contain non-whitespace text and retain their original spelling.

`Measurement` associates a stack, nominal retained percentage in (0, 100], metric implementation ID and unit with a numeric outcome or a `Reason`. A region-level value carries its ROI ID. A value aggregated across regions carries its aggregation rule. The `available` property includes valid zero. NaN and either infinity produce a reason with code `non_finite_result` and an explanation.

`Finding` attaches a reason to a recording or stack. `Eligibility` records exclusions for one recording and one `AnalysisPurpose`. An empty tuple of exclusions means eligible for that purpose. Callers supply the exclusions. Eligibility rules, registry parsing and export representations belong to later milestones.

## Run directory and exports

Create a unique run directory under the selected output root, normally `results/`. Use the shared run ID in `run.json` and every CSV. Write each artifact completely before publishing it and write the final run status last. An artifact inventory reflects completed files. Keep older runs even when a new run fails or is cancelled.

**Run JSON.** Include run identity and termination status, selected scope and other invocation choices, the registry hash, resolved settings, applicable input and stack IDs and paths, hashes of measured TIFFs, saved ROI and verification, validation findings, and the file inventory. Record application version, source commit and worktree state when available, Python and relevant installed dependency versions, OS and architecture, lockfile SHA-256 when available, elapsed time, and stochastic generator, seed and parameters when used. Record where a partial run stopped and the outcomes and artifacts available to consumers. The schema must let the GUI reopen a historical CLI or GUI run using saved results and context after registry changes.

**Long-form CSVs.** The following table specifies logical datasets. Exact filenames and column names remain open. Every table carries its applicable object, session, recording, stack, metric, percentage, role, and configuration identifiers and units where relevant.

| Logical dataset | Row and payload |
| --- | --- |
| Measurements | One outcome per stack and metric at each produced ROI or stack-summary level, with optional ROI identity or aggregation rule. |
| Reference comparisons | One tested stack and metric comparison against the same recording's reference, with both operands identified where available. |
| Recording eligibility | One recording and purpose, carrying the decision and reasons even if no measurement exists. |
| Pareto membership | One tested variant of a recording with a computed front, with both criteria, metric IDs, and membership. |
| Session summaries | One summary per applicable grouping, statistic, tested percentage and metric or recurrence outcome, including counts. Pareto recurrence carries numerator, eligible denominator, and exclusions. |
| Object summaries | Session-level evidence for an object and approved across-session summaries, with contributing counts and units. |

Write an empty numeric CSV field for unavailable values with status and reason. Write valid zero numerically and use round-trippable precision for other values. Use standard JSON representations for absence and finite numbers, with explicit status and reason rather than non-finite numeric literals. Keep scientific exclusions visible. Generate PNG and vector PDF from the same structured results with units, labels, and applicable counts. See [architecture](ARCHITECTURE.md#background-work-and-operational-errors) for publication and cancellation behavior.
