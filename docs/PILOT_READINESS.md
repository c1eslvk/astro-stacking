# Pilot readiness · 13 December 2026

**Update of 14 December 2026.** See the [external recording inventory and proposed settings](PILOT_INTAKE.md). [Pilot assignments and technical findings](PILOT_FEASIBILITY.md) are recorded. D22 authorizes high-precision pilot conversion trials. The [manual checks](pilot/MANUAL_CHECKS.md) are complete. Resolve O03 and verify both full recordings. Full generation awaits separate approval. The [pilot plan](PILOT_STUDY.md), [methodology](RESEARCH_METHODOLOGY.md) and [protocol](EXPERIMENT_PROTOCOL.md) govern the work. This checklist implements those decisions without adopting any candidate metric or threshold.

## 1. Identify the material

Two pilot recordings provide twelve planned conditions. Keep both out of the main sample. The older lunar recording is excluded. No lunar pilot is currently authorized.

| Target | Pilot source status | Percentages from one PIPP output | Specific inspection |
|---|---|---|---|
| Jupiter | DSCF5602 | 5, 10, 25, 50, 75, 100 | Check that structured detail and relatively uniform illuminated areas remain comparable away from the limb. |
| Saturn | DSCF5574 | 5, 10, 25, 50, 75, 100 | Check disk and ring coverage separately. Record whether resolved ring detail could be used and why. |

Check original-field visibility, the Barlow configuration if recoverable, camera clock and any other unresolved acquisition metadata. Retain the source mapping before reviewing numerical quality results.

## 2. Establish the processing controls

Continue the local working registry described in the [technical record](PILOT_FEASIBILITY.md). The [empty template](pilot/registry.template.json) is for new setups. Use the [recording worksheet](pilot/RECORDING.md) once per MOV. Keep originals read-only and store derived PIPP files, stack sets, configuration logs and run outputs separately. Do not populate missing variants with invented file entries.

Before producing the first series, the author and operator should agree on a **trial configuration** and retain its settings or screenshots. Final settings depend on the pilot.

1. **PIPP (O03).** Record the installed version, conversion, centering, crop and output format. Exclude absent and partial targets only after source review. Disable quality ranking and rejection. Reconcile all source indices through the eligible intermediate and verify precision.
2. **AutoStakkert! (O03, O11).** Record the installed version and version-specific evidence for the selection method, ranking and quality settings, alignment points, crop, output scale, color processing and count reporting. Establish the eligible pool after preprocessing and verify what the 100% export actually includes. Keep reported selected counts or an explicit reason for missing counts. Never infer a rounding rule from nominal percentages.
3. Generate all six variants from that same PIPP output. Change only retained percentage. Export single-image uncompressed unsigned 16-bit RGB TIFFs without sharpening, further processing or per-variant automatic color adjustment. Preserve the logs. If a setting changes, regenerate the affected series and keep the previous attempt identifiable.

## 3. Inspect and freeze the regions for each series

Use the [verified Windows release](WINDOWS_RELEASE.md) and its [desktop installation](WINDOWS_INSTALL.md). From the installed project root, substitute the actual working registry path.

```powershell
$registry = 'D:\Study\experiment.json'
.\.venv\Scripts\afs.exe validate --registry $registry --all
.\.venv\Scripts\afs-gui.exe $registry
```

- Check object identities, pilot roles, unique files and one entry per expected percentage. Read every finding. An empty registry can return success. A report of five readable headers out of five registered stacks can still omit a required sixth variant. Header validation cannot establish successful pixel decoding.
- Before viewing comparative values, inspect all variants in the linked previews. Normally draw integer rectangles on 100%. Record illuminated detail and relatively uniform on-object noise regions separately. Check edge effects, clipping, texture and alignment at every percentage, especially 5%. Omit unusable background with a reason. Record candidate region sizes, counts and exclusions (O05).
- Confirm the same structures, position and scale visually. Save the review in the GUI and validate again. If geometry fails, try regeneration first. New registration or interpolation requires separate approval. Recheck the review after changes to inputs or regions.
- For a diagnostic decode and export check after review, use **Analyze** for the selected pilot recording and choose a separate output directory. Inspect `run.json`, findings, unavailable values and the log. Retain the registry snapshot, release manifest and digest with the run ID. Keep valid auxiliary measurements for incomplete sets under the [exclusion rules](EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions). A missing or invalid 100% prevents paired changes. An alternate ROI basis cannot replace that numerical reference.

## 4. Prepare candidate trials separately

The [shipped diagnostics](../src/astronomical_frame_selection/analysis/diagnostics.py) measure mean stored red intensity over the stack and each verified detail rectangle. They exercise decoding and pairing. They provide no scientific sharpness, contrast, noise or color-stability result. The interfaces pass no Pareto criteria. An empty diagnostic front cannot answer a research question.

**Before candidate execution (O05, O06, O09, O12)** obtain author agreement on the trial definitions, then implement and test the candidates with explicit settings and recorded dependencies. Specify the working intensity representation, channel combination, units, valid pixels, treatment of clipping, edge support, aggregation over regions and reasons for unavailable outcomes. Verify TIFF encoding before interpreting intensities. An implementation for evaluation remains provisional.

| Candidate from the pilot plan | Choices to specify before testing | Evidence to collect |
|---|---|---|
| Laplacian variance and mean squared gradient after smoothing | Derivative kernels, normalization, smoothing scale and border handling | Compare blur alone, noise alone and combined blur and noise. Flag a higher score on a blurrier, noisier image and loss of fine detail after smoothing. |
| Median of the ratios of local standard deviation to local mean across valid windows | Window size, stride, spread convention and dark-window rule | Vary local contrast at fixed blur and noise. Check dark areas, clipping and window scale. |
| Wavelet-detail median absolute deviation | Wavelet, level, subbands and conversion to a noise estimate | Compare known injected noise with estimates in uniform and structured patches. Check residual texture and black clipping separately. |
| Relative R/G and B/G changes | Illuminated support, aggregation order, denominator rule and encoding | Compare with the same recording’s 100% variant under common color settings. There is no calibrated absolute color reference. |

For each controlled trial record the base image ID, generator and seed when applicable, independent perturbation levels, order, units, clipping and expected response **before** execution. Retain unperturbed controls. Log observed responses, deviations and disagreements with visible detail separately. Check interpretability on each target before recommending a definition. Keep synthetic evidence and observational outputs distinct.

## 5. Capture evidence and decide what to freeze

Use one row per execution in a working copy of the log below. Include cancelled and failed attempts. Link the input manifest, configuration, logs and run directory. Record any rerun against its predecessor. Use separate rows for different candidate configurations on the same input.

| Run ID and purpose | Input IDs and scope | Code, environment, settings and seed | Expected check | Status, observations, exclusions and evidence path |
|---|---|---|---|---|
| | | | | |

For O10, verify the target Windows system (Ryzen 7 7800X3D, 32 GB RAM, RTX 4070 Ti). Start with sequential CPU execution. Record Windows and library versions, metric configuration, actual counts, dimensions for the two planets, timing boundaries, memory sampling method and units. Measure one recording and a representative batch separately. Report elapsed seconds, peak memory, TIFF hashing cost, progress, GUI responsiveness and delay from cancellation request to stop. Label diagnostic timings separately. A two-recording pilot cannot establish full-study batch performance. Numerical limits and optimization decisions await measurements.

**After the pilot, before main analysis**, return the following evidence to the author for approval and record decisions and rationale in the [decision log](DECISION_LOG.md).

- Processing records, reference checks, ROI suitability and deviation handling (O03, O05). Decide whether 5% adds usable evidence beyond the provisional 10%, 25%, 50%, 75% and 100% set and freeze full-set validation (O04).
- Candidate evidence, formulas, parameters and invalid cases (O06, O09). A complete front requires valid detail sharpness and on-object noise at every configured percentage. Supplementary background or color gaps alone do not disqualify it.
- Dispersion, agreement, near-zero handling and cross-session recurrence presentation (O07). One pilot recording per object cannot establish repeatability across sessions. Consult the supervisor before any formal inference (O08).
- Benchmark results and any justified acceptance limits or software changes (O10). Freeze the approved protocol, code, environment and configuration before main analysis.

Title reconciliation (O01), broader literature work (O11) and optional standalone delivery (O13) can proceed independently of intake. Track unresolved items in [Open questions](OPEN_QUESTIONS.md).
