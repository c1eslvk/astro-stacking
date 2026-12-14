# Data formats and contracts

The semantics below are **confirmed** unless marked otherwise. The version-1 registry, TIFF reader and saved ROI checks below are implemented. Run and export schemas remain illustrative where the relevant [implementation milestone](IMPLEMENTATION_PLAN.md) is pending. See the [experiment protocol](EXPERIMENT_PROTOCOL.md) for required research metadata.

## Experiment registry

Use one manually maintained UTF-8 JSON registry with a format version, study settings, and an object → observing session → recording → actual stack hierarchy. Record dataset role explicitly. Preserve relationships and stable identifiers in results.

| Level | Required semantics |
| --- | --- |
| Study settings | Expected percentages by dataset role, with the 100% reference. The pilot uses 5%, 10%, 25%, 50%, 75%, and 100%. The main-study list remains provisional. Resolve the requested metric implementations and parameters before analysis. The exact metric settings layout remains open. |
| Object and session | Object and session identities and their relationship. Keep observing sessions distinct in aggregation and preserve acquisition context. |
| Recording | ID, dataset role, source MOV identifier or path, capture time, equipment and optics, ISO, exposure, FPS, original frame count, and deviations. Associate the PIPP output, input and output counts, version and settings, and AutoStakkert! version, settings, and eligible frame pool. Record the shared ROI selection and verification. |
| Actual stack | Identity, nominal retained percentage, TIFF path or source identifier, actual selected frame count when available, and validation status, deviations or exclusions where applicable. Keep configuration and log references where available. |

Expected variants are independent of actual entries. A missing 25% file must remain detectable even when the actual list has no 25% entry. Preserve list entries until structural checks and percentage uniqueness checks finish. Two actual stacks at the same percentage are a conflict whose findings identify both sources. Reject duplicate field names in JSON objects separately. Keep missing metadata explicit, with a reason where useful, and preserve notes and deviations as fields. Use the actual frame count if available. A nominal percentage alone cannot establish it.

### Implemented version 1

This synthetic registry illustrates one entry in an incomplete pilot recording. The input file specifies the expected percentages independently of the registered stacks.

```json
{
  "format_version": 1,
  "study_settings": {"expected_percentages": {"pilot": [5, 10, 25, 50, 75, 100]}},
  "objects": [{
    "object_id": "moon",
    "sessions": [{
      "session_id": "session-a",
      "recordings": [{
        "recording_id": "capture-1",
        "dataset_role": "pilot",
        "metadata": {"iso": null, "missing_reasons": {"iso": "Capture log unavailable"}},
        "stacks": [{
          "stack_id": "reference",
          "retained_percent": 100,
          "path": "stacks/reference.tif",
          "selected_frame_count": null,
          "missing_reason": "Stacking log unavailable"
        }]
      }]
    }]
  }]
}
```

The reader accepts integer version 1 and rejects malformed UTF-8 or JSON, duplicate keys at any depth, non-finite numbers, unknown structural fields and unsupported versions. All hierarchy arrays are required and may be empty. Each role used (`pilot` or `main`) needs a configured list of distinct numbers in (0, 100] including 100. Configure the approved pilot list explicitly. Supply a main list only when applicable.

IDs are nonblank, case-sensitive strings scoped to their parent. Duplicate object, session or recording IDs among siblings are structural errors. Repeated stack IDs and percentages produce inspectable conflicts. Scope is either all recordings in registry order or one recording by unambiguous local ID or full `RecordingId`. An ambiguous local selector reports the matching identities.

The reader compares expected and actual nominal percentages using the exact values of their JSON numeric tokens. For example, `1e2` and `100` identify the same reference. A value of `99.999999999999999` identifies a separate variant and `100.000000000000001` exceeds the upper bound.

For drift recordings, preserve the original frame count separately from PIPP counts and the audited eligible total. Link the source-index ledger from recording metadata. Leave `eligible_frame_pool` null until the reviewed set has been reconciled. Use `selected_frame_count` for a supported selection count and extra stack metadata for distinct contributor counts and log references. No new schema fields are required.

An actual stack requires its ID, percentage and file path. The reader keeps the original path and anchors relative paths to the registry directory. Native absolute paths are accepted. Partially rooted paths such as drive-relative Windows paths are rejected. The same `resolve_path(registry.path, source)` helper is available for metadata values that represent dataset paths. The actual count is a nonnegative integer or null. Omitting it produces the same unavailable value as null. An optional nonblank `missing_reason` explains an unavailable count.

Each hierarchy entry accepts a `metadata` object for notes, settings, deviations, validation or exclusion reports and log references. Recording metadata recognizes `source_mov`, `capture_time`, `equipment`, `optics`, `iso`, `exposure_seconds`, `fps`, `original_frame_count`, `pipp_output`, `pipp_input_count`, `pipp_output_count`, `pipp_version`, `pipp_settings`, `autostakkert_version`, `autostakkert_settings`, `eligible_frame_pool` and `deviations`. Absent entries in this list become null. Optional `metadata.missing_reasons` maps missing field names to nonblank explanations. Additional metadata and study settings retain their supplied JSON values. The reader preserves the optional recording-level `roi` object for later geometry and verification checks.

`read_registry(path)` reports structural errors with the filename. `inspect_recording(registry, recording)` checks registered entries and file presence. Findings identify the recording, applicable percentage, reason and affected source entries. Codes include `missing_variant` for an absent entry, `missing_file` for an entry without a regular file, `file_access_error` for a failed filesystem inspection, `unexpected_variant`, `duplicate_variant` and `duplicate_stack_id`. File presence alone establishes neither TIFF validity nor scientific eligibility.

Recording fields `original_frame_count`, `pipp_input_count`, `pipp_output_count` and `eligible_frame_pool` follow the same nonnegative integer or null rule as the stack's selected count. Within a recording, `shared_source` identifies different nominal percentages assigned to the same source. The finding preserves all implicated entries in registry order. Inspection uses filesystem identity when available, including for hard links, and otherwise compares normalized absolute paths.

## TIFF and ROI

Input supports `.tif` and `.tiff`, one image, no compression, RGB photometric interpretation, three unsigned 16-bit samples per pixel, and valid image dimensions. Decode exact samples into `uint16` pixels with shape `(height, width, 3)` and order R, G, B. Treat unsupported profiles, pixel decoding errors, and incompatible recording geometry separately. A 448 × 448 example is documented in the protocol, while the supported profile allows other valid dimensions.

Store ROI as recording-scoped lists with a local region ID and purpose. Detail and on-object noise are distinct purposes; background noise is optional when a suitable area exists. Each pilot rectangle uses integer `x`, `y`, `width`, and `height`. The top-left pixel is `(0, 0)`. The bounds are half-open, corresponding to `pixels[y:y+height, x:x+width]`. Width and height must be positive, and the entire rectangle must fit the applicable source image.

Store the basis stack and its image dimensions with the selection. The normal basis is the 100% stack. The [incomplete-set protocol](EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions) permits an alternate available basis. Region purpose values are `detail`, `on_object_noise` and `background_noise`. Their counts, scientific suitability and final selection rules remain pilot decisions.

**Reading pixels.** `inspect_tiff(path)` requires a terminating image directory and one logical RGB image. `decode_tiff(path)` additionally checks strip or tile coverage and rejects pixel ranges overlapping the TIFF header, directories or external tag values. Valid pixels may precede the image directory. Both contiguous and separate RGB planes yield a read-only array in stored raster coordinates. Rows, columns and sample intensities undergo no display rotation, rescaling or interpolation. `region.slices(size)` returns checked row and column slices for indexing that array. `StackReadError.reason` distinguishes a missing file, unreadable TIFF, unsupported profile and pixel decoding failure.

**Reviewing a recording.** `inspect_recording_inputs(registry, recording)` returns the M02 findings, supported stack headers, parsed ROI, additional findings, current review scope and verification flag. It compares dimensions against the available basis, then the reference, then the first supported stack if neither is available. The saved source size must match, and rectangles must fit each applicable raster. A geometry or bounds failure identifies the affected recording or stack. Header inspection does not decode pixels.

**Recording a manual review.** Start with `verification.status` set to `pending`. After visually checking the regions on the available stacks, record `status: "verified"`, their local IDs in `reviewed_stack_ids`, and the returned `review_scope_sha256` in `scope_sha256`. The digest binds the recording identity, basis, source dimensions, identified rectangles and purposes, and the registered stack IDs, percentages, original paths and SHA-256 digests of header-supported TIFFs. The reader streams file bytes for these digests when a valid ROI definition is supplied. Legacy records without a matching digest require renewed review.

The verification flag applies only to the reviewed stack subset. Unavailable entries retain their own findings. The named basis must identify an available, header-supported stack in the recording. If the basis is unavailable, the saved rectangles remain accessible for inspection. To review an incomplete set, check their applicability on an available alternate stack, record its identity and dimensions as the basis, and review the remaining compatible stacks. A restored file, changed content, edited rectangle or changed registered set invalidates the saved scope. A pending review, ambiguous stack mapping or incompatible geometry cannot establish verified status. Successful verification records an operator's assessment of correspondence. Pilot suitability and main-analysis eligibility require their separate checks.

**Desktop writes (M09).** The [review window](../README.md#desktop-stack-review) only writes on an explicit save. The writer replaces the selected recording's entire `roi` object, including its verification, or inserts it when absent. Keep additional notes in recording metadata. Other JSON values retain their original tokens, including high-precision percentages. The writer checks for external edits against the loaded registry digest, checks the bytes again before replacing the file and publishes through a sibling temporary file. This single-user workflow provides no concurrent editing lock.

The first rectangle takes its basis from the drawing pane. Drawing on another stack with existing regions requires confirmation to change the shared basis. The editor fixes the start point in source coordinates at mouse press, so zooming during the drag preserves it. Confirmed clearing writes `"roi": null` for that recording, removing the selection and its review together. The same registry checks protect saves and clears.

Editing a region or changing the basis clears the displayed set. A stack counts after a visible preview paints all current rectangles together within the image and viewport. Decoding alone, a failed preview or a clipped region cannot satisfy this check. The count records rendering only. The operator still checks correspondence on all supported stacks and explicitly confirms the review. Saving a verified selection repeats the shared inspection and compares the current supported IDs and file digests with those displayed. A pending save carries no review digest.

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

### Measuring an individual stack (M04)

In [analysis/metrics.py](../src/astronomical_frame_selection/analysis/metrics.py), a `MetricDefinition` associates an implementation ID with its scientific outcome, unit, region purpose (or whole-stack input), function, named scalar defaults and parameter validator. `MetricCatalog.resolve` takes a mapping from selected IDs to overrides. It resolves every selection before execution and returns the definitions with read-only effective parameters. A validator raises `ValueError` on invalid settings. Keep the resolved selection with its measurements for configuration traceability.

`measure_stack(stack, pixels, regions, metrics)` accepts decoded RGB16 samples, the applicable source-coordinate regions and that resolved selection. Each call to a metric receives a read-only float64 copy of the exact half-open rectangle or full raster, the original region (or `None`) and the effective parameters. Conversion preserves every uint16 sample exactly before arithmetic. Channels retain RGB order. Region inputs have no neighboring pixels outside the rectangle. Each matching ROI produces a separate measurement with its ID. A whole-stack function runs once.

A function can return a numeric scalar or a structured `Reason` for a known failure. Missing regions, invalid bounds and non-finite outcomes carry reasons. Unexpected exceptions propagate. The catalog is populated by the caller. M04 exercises this interface with test functions. Scientific implementations, working intensity definitions, filter conventions and aggregation rules await pilot decisions.

Pass the immutable `ResolvedSelection` returned by `MetricCatalog.resolve` directly to `measure_stack`. A hand-assembled sequence raises `ConfigurationError` before the first metric call. Resolve a new selection to change parameters or combine implementations.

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

`Finding` attaches a reason to a recording or stack. `Eligibility` records exclusions for one recording and one `AnalysisPurpose`. An empty tuple of exclusions means eligible for that purpose. Callers supply the exclusions. M05 applies the recording-level eligibility rules below.

## Recording and batch results (M05)

Call `workflow.analyze(path, catalog, selections, recordings=..., pareto=..., progress=..., cancel=...)`. A selector can be a scoped recording ID, an unambiguous local ID or a sequence of selectors. Omitting it selects all recordings. Repeated selectors identify one recording. The workflow reads the registry once and resolves metric parameters before inspection. The returned settings retain the parsed hierarchy, expected percentages by dataset role, selected IDs in registry order, metric definitions, effective parameters and optional named Pareto inputs.

Each recording result carries its inspection, all inspection and decode findings, absolute measurements, reference comparisons and three eligibility records. Stacks follow registry order and metrics follow selection order. Entries with ambiguous identity, percentage or source retain their inspection findings and are skipped. A whole-stack metric can produce an auxiliary value without verified ROI. Region-dependent metrics carry the ROI reason until the selection has been verified. Analysis fingerprints every supported TIFF during inspection, including inputs with missing or invalid ROI. Before decoding pixels it checks the SHA-256 digest on the open file. A digest mismatch produces a local `source_changed` finding and the workflow continues with other stacks.

For a tested value and its matching 100% reference, the signed difference is tested minus reference in the metric's original unit. Both values belong to the same recording, resolved implementation, ROI and aggregation rule. The comparison function rejects a measurement from another scoped recording, including when its local stack and region IDs match. Mixed integer and float operands are subtracted using their exact numeric representations. An integral result stays an integer. A fractional result is rounded once to binary64, and overflow yields `non_finite_difference`. Two integers use exact integer subtraction and two floats use binary64 subtraction. The reference itself has a zero baseline difference when valid. Each measured row has a comparison carrying the tested measurement, unique registered reference ID if available, and a finite difference or a reason. Absent entries and stacks that could not be decoded are identified by their findings. A verified subset may yield paired differences even when the complete-set analysis excludes the recording.

Auxiliary absolute eligibility requires an available value. Main paired eligibility requires a main-role recording, a complete verified set free of structural or decode findings, and at least one available non-reference change. Individual comparison rows retain their own availability. At preparation, the sharpness implementation must declare the scientific outcome `detail_sharpness` on `detail` regions and the on-object noise implementation must declare `on_object_noise` on `on_object_noise` regions. These identifiers specify roles shared by candidate implementations. The pilot determines the formulas. Full-front eligibility checks the complete verified set and both explicitly named criterion implementations at every configured percentage. Pilot recordings retain their role for separate analysis. A criterion with several ROI values and no approved aggregation cannot supply a single front input. Supplementary metric failures affect only the applicable outcomes. M05 records eligibility without deriving a front.

The progress callback receives the stage, recording, stack and metric where applicable, plus completed and total counts for the current loop. The workflow checks the supplied threading event before recording inspection, each TIFF header and fingerprint read (`inspect_stack`), each decode, each metric implementation and recording comparison. Cancellation returns the checkpoint in `stopped_at`, prior recording results and measurements already finished in the current recording. Cancellation between TIFF inspections identifies the next stack and preserves previously completed recordings. The active recording enters the results only after inspection finishes. An interrupted recording has no comparison or eligibility decisions. The selection and checkpoint identify outstanding work. Unexpected exceptions propagate with their original traceback.

## Descriptive and Pareto summaries (M06)

The shared workflow returns recording, session and object evidence for one resolved metric selection. Each recording retains its dataset role, measurements, comparisons and purpose-specific eligibility. A completed eligible recording also carries `membership`, with one point for each configured percentage, including 100%. Each point refers to the sharpness and on-object noise comparisons, including absolute values, reference changes or reasons, units, implementation IDs, stacks and ROI. Empty membership is explained by the eligibility or cancellation record.

Front membership uses the two **absolute** values in their original units. For sharpness `s` and noise `n`, variant A dominates B when `s_A >= s_B` and `n_A <= n_B`, with at least one strict inequality. Each point is tested against every other point in the same recording. The comparisons use the finite values at their stored precision. Exact ties can share membership. A partial set cannot yield a full front.

On completion, `run.objects` groups selected recordings by object and dataset role. Each object retains its individual sessions, session count and selected recording count. A session lists the selected recording IDs. For each configured percentage and selected implementation, it reports the median of the available **within-recording differences**, its unit, contributing IDs and recording count, and exclusions. Effective parameters come from the parent run settings. A recording contributes once per row. A single ROI value can contribute regardless of its recording-local ID. Multiple ROI values for the same metric and percentage carry `roi_aggregation_unset` until an aggregation rule is approved. A missing metric excludes only the affected rows wherever other eligibility conditions hold. Zero contributions yield `no_paired_values`.

For an even count, the in-memory median is the exact midpoint of the two stored central values. An integral midpoint is an integer and a fractional midpoint is a Python `Fraction`. For an odd count, the stored middle value is retained. Pilot summaries apply the complete-set checks within their own cohort. Structural exclusions continue to apply there. Auxiliary values from incomplete recordings remain accessible in the recording results.

Each session recurrence row reports the count of eligible recordings placing its percentage on the front and the total count eligible for a full front. The proportion is an exact fraction or `no_eligible_fronts` for a zero denominator. The session carries the full-front exclusion decisions. Between-session evidence retains the individual session medians and recurrence counts. Dispersion, practical thresholds, agreement statistics and additional cross-session summaries await pilot approval.

The `aggregate` checkpoint follows the completed recording comparisons and has no active recording ID. Cancellation there retains all finished recording results and fronts. Any cancelled run has `objects=None`; a completed empty selection from an empty registry has an empty object tuple.

## Run directory and exports

Create a unique run directory under the selected output root, normally `results/`. Use the shared run ID in `run.json` and every CSV. Write each artifact completely before publishing it and write the final run status last. An artifact inventory reflects completed files. Keep older runs even when a new run fails or is cancelled.

**Run JSON.** Include run identity and termination status, selected scope and other invocation choices, the registry hash, resolved settings, applicable input and stack IDs and paths, hashes of measured TIFFs, saved ROI and verification, validation findings, and the file inventory. Record application version, source commit and worktree state when available, Python and relevant installed dependency versions, OS and architecture, lockfile SHA-256 when available, elapsed time, and stochastic generator, seed and parameters when used. Record where a partial run stopped and the outcomes and artifacts available to consumers. The schema must let the GUI reopen a historical CLI or GUI run using saved results and context after registry changes.

**Long-form CSVs.** The following table specifies logical datasets. Every table carries its applicable object, session, recording, stack, metric, percentage, role, and configuration identifiers and units where relevant.

| Logical dataset | Row and payload |
| --- | --- |
| Measurements | One outcome per stack and metric at each produced ROI or stack-summary level, with optional ROI identity or aggregation rule. |
| Reference comparisons | One tested stack and metric comparison against the same recording's reference, with both operands identified where available. |
| Recording eligibility | One recording and purpose, carrying the decision and reasons even if no measurement exists. |
| Pareto membership | One tested variant of a recording with a computed front, with both criteria, metric IDs, and membership. |
| Session summaries | One summary per applicable grouping, statistic, tested percentage and metric or recurrence outcome, including counts. Pareto recurrence carries numerator, eligible denominator, and exclusions. |
| Object summaries | Session-level evidence for an object and approved across-session summaries, with contributing counts and units. |

Write an empty numeric CSV field for unavailable values with status and reason. Write valid zero numerically and use round-trippable precision for other values. Use standard JSON representations for absence and finite numbers, with explicit status and reason rather than non-finite numeric literals. Keep scientific exclusions visible. Generate PNG and vector PDF from the same structured results with units, labels, and applicable counts. See [architecture](ARCHITECTURE.md#background-work-and-operational-errors) for publication and cancellation behavior.

### Saved run format 1 (M07)

[`runs.analyze_and_save`](../src/astronomical_frame_selection/runs.py) accepts the same analysis inputs as `workflow.analyze`, plus `output_root` and optional JSON-compatible `stochastic` metadata. When using randomness, supply the generator identity, seed and effective parameters. A UTC timestamp and UUID identify each directory. The caller receives the directory on completion or cancellation. Fatal errors propagate with a directory note when the run can be recorded.

Open the directory with `read_run(directory)`. The returned dictionary comes from `run.json` alone. Check `format_version`, `status` (complete, cancelled or failed), `stopped_at`, `batch_summarized` when available and `artifacts` before using results. The inventory includes successfully published exports and the closed log. The manifest itself is published last. A directory without a manifest has no finalized status.

The reader rejects malformed format-1 records with `ValueError`. It checks run identity, status, inventory structure, table names, required columns, row run IDs and outcome availability. Completed and cancelled runs also require a registry digest, resolved metrics, runtime provenance, selection and inspection records, and a published log. A completed run requires the full selected scope, completed aggregation and all six CSV names in its inventory. A valid empty registry can yield six empty tables. Cancellation requires a checkpoint. Only export cancellation can retain batch summaries. Early failures can precede configuration, tables or log creation. These checks use the manifest alone. They do not authenticate the file or verify files on disk.

The parsed registry under `settings.registry` includes the SHA-256 of the bytes parsed. The selected scoped IDs, effective metric definitions and Pareto selection accompany it. Each inspected recording in `recordings` links findings and saved review scope to header hashes. A header can precede a decode failure. Only produced measurement rows indicate that measurement reached that stack. The environment records package versions, Python, platform, architecture and available checkout information. Git state is sampled before creating the output directory or opening the log. This includes pre-existing untracked files visible to Git. An installed wheel can have null Git and lockfile fields.

The [column definitions](../src/astronomical_frame_selection/reporting/tables.py) also name the six arrays under `tables`. Each array has a corresponding UTF-8 CSV on successful completion.

| File | Interpretation |
|---|---|
| `measurements.csv` | Absolute outcomes. Join configuration by run and metric ID. |
| `comparisons.csv` | Signed changes. Match the reference stack within the same recording, metric, region and aggregation rule. |
| `eligibility.csv` | One decision per assessed recording and purpose, with structured exclusions. |
| `pareto.csv` | Criterion values, units, region IDs and front membership per tested stack of eligible recordings. |
| `sessions.csv` | Median changes with contributor counts, or recurrence with numerator and eligible denominator in `count`. |
| `objects.csv` | Individual session rows with object and role totals for sessions and selected recordings. |

JSON represents decimal percentages as exact strings when parsed as decimals. Fractional midpoints and recurrence ratios use integer `numerator` and `denominator` fields, with exact fraction text in CSV. Read these fields as fractions before numerical use. Contributor and exclusion lists in CSV contain JSON. A missing numeric outcome has a null JSON value, blank CSV value and an explicit reason. A measured zero has available status.

[Matplotlib figures](../src/astronomical_frame_selection/reporting/figures.py) use the same rows for each numbered PNG and vector PDF pair. Recording panels show absolute values, changes and available fronts. Session panels show medians and recurrence separately for each object and role. Ordinary plots use linear floating-point coordinates. An axis switches to explicitly labeled ordered positions when a nonzero magnitude falls outside $[10^{-100},10^{100}]$ or adjacent display values differ by at most $10^{-12}$ times the larger absolute magnitude. These display bounds leave room for tick calculations and avoid merging close coordinates. Equal values share a position. Equal spacing on an ordered axis conveys rank only. Long tick labels use an index and approximate scientific notation. Numerical comparisons and Pareto membership use the original values, which remain available in the tables.

Cancellation during analysis retains finished rows in JSON and omits batch summaries and exports. After aggregation, the export checkpoint counts completed files out of the six tables and two files per figure. Cancellation here retains computed summaries and only the published files. The diagnostic log records findings, omissions, exclusions, termination and fatal tracebacks. A required export failure marks the run failed. A diagnostic write or publication error also fails the run, even if the logging library suppresses the exception. An incomplete log is excluded from the inventory. The manifest retains completed exports and the error when it can be written. A failure writing the manifest itself propagates to the caller.

**Export integrity (M10 corrective pass).** New format-1 snapshots include an optional `export_sha256` object mapping published CSV, PNG and PDF filenames to lowercase SHA-256 digests. The writer hashes each completed temporary file and records its digest only after publication. Cancelled and failed runs retain entries for finished exports. The diagnostic log and manifest are outside this mapping.

The desktop checks the exact bytes it previews or copies. When the mapping is present, a missing or mismatched digest prevents use of that export. The snapshot and unaffected files remain accessible. This detects accidental replacement relative to the stored manifest and provides no authentication of the manifest itself. For older snapshots without the mapping, the browser checks the CSV header, row count and each data row's run ID. A header-only table has no row identity to check. Legacy figures carry a visible warning because their bytes cannot be verified against a stored digest.

### CLI diagnostics (M08)

The desktop analysis action introduced in M10 uses the same diagnostic selection, parameters and saved-run format. The interface preserves saved values and displays a rational value as a numerator and denominator. For historical runs, the snapshot determines which tables and files are available. An empty table has no saved rows. Consult the termination status, checkpoint and eligibility evidence before interpreting an omission.

The [console entry point](../src/astronomical_frame_selection/cli.py) uses the version-1 reader and recording selector for both commands. Validation reports the number of readable headers relative to registered stacks, whether the saved manual review matches, and the number of findings. A truncated pixel segment can pass header inspection and fail during analysis. Validation leaves the output directory untouched.

Analysis calls the shared saved-run workflow with [two diagnostic implementations](../src/astronomical_frame_selection/analysis/diagnostics.py). For a nonempty pixel set $A$, both compute $|A|^{-1}\sum_{(x,y)\in A} I[y,x,0]$ in analog-to-digital units (ADU). Channel zero is the stored red sample. The executor supplies binary64 samples. Neither implementation has adjustable parameters.

| Implementation ID | Pixel set |
|---|---|
| `diagnostic.stack_red_mean` | All pixels of the decoded stack, including when a region review is unavailable. |
| `diagnostic.detail_red_mean` | Each verified detail rectangle separately. Missing or unverified regions yield a reason. |

These diagnostics exercise source decoding, region selection and pairing. A difference measures a change in encoded mean intensity. Scientific interpretation of image quality requires pilot evidence. The CLI supplies no Pareto criteria. The saved run therefore records `pareto_inputs_unset`, empty membership and unavailable recurrence. A completed diagnostic run can include these exclusions.

The CLI reports the saved directory on a single stdout line for complete and cancelled analyses. Progress and diagnostics go to stderr. Both streams use UTF-8 when redirected. Selection errors detected during analysis preparation may leave a failed run with a diagnostic log. A failed operation emits no success path on stdout.

On Windows, the [shared path helper](../src/astronomical_frame_selection/storage/paths.py) applies extended-length syntax when reading registries, checking file presence, opening TIFFs for hashing and decoding, publishing artifacts and reopening runs. The registered source spelling remains part of the manual review digest. Internal prefixes leave saved path identities and the reported output directory intact.
