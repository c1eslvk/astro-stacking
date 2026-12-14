# Project handover · 14 December 2026

Resume at the [two manual checks](pilot/MANUAL_CHECKS.md). M01–M11 are complete and approved. The pilot feasibility record (`daf28f7`) and initial handover (`4f1bc53`) precede D22 on `main`. Preserve unrelated thesis edits, including the thesis row in PROJECT_STATUS.md. Full stack generation awaits author approval. No pilot or main-study comparisons are available. Start with the [feasibility report](PILOT_FEASIBILITY.md), [decisions D04 and D19–D22](DECISION_LOG.md) and [open questions](OPEN_QUESTIONS.md).

## Software checkpoint

The author approved M11 on 13 December. Commit `1b0f7b9` contains the corrected release builder and verification record. The [Windows source release](WINDOWS_RELEASE.md) packages application revision `0a2c226`. Use that revision to reproduce the recorded ZIP.

The 14 December recheck reproduced the archive byte for byte. All 288 checkout tests and 283 packaged tests passed. The checkout includes five builder tests. Fresh Windows installations verified CLI execution without Qt, native desktop launch, reopening a CLI run and agreement across six synthetic result tables from a separate working directory. These tests establish software behavior only. Scientific metrics still require definition, implementation and evaluation.

## Decisions and local evidence

Jupiter DSCF5602 (3,810 frames) and Saturn DSCF5574 (8,760) are pilot-only. Exclude the old lunar material. The camera drifted across each planet. Include every fully visible target in the original raster, including Saturn’s rings, regardless of blur. Exclude absent or clipped targets. Preserve source order and disable PIPP quality filtering, sorting and weighting. AutoStakkert! ranks one fixed eligible pool per recording. Its 100% stack must include every eligible frame exactly once.

**D22 approves pilot tests only** of independent high-precision RGB decoding → 16-bit color SER → PIPP 2.5.9. Direct MOV trials yielded eight-bit output. Two small SER trials preserved all tested crop samples. Full-drift precision, centering, padding, threshold, window geometry, global ranking, Noise Robust 4, AP size 24 and brightness limits remain unverified. The main procedure is open.

- `results/feasibility-20261214/` holds `pilot.json` with the original MOV paths, `sha256.json`, corrected `*_review.csv` mappings, `blind_review/`, labeled `edge_review/`, `precision.csv` and the two cropped SERs in `pipp_20261214_091842/`. Keep labeled evidence hidden during review. See the [selected digests](pilot/feasibility-sha256.json). A clone alone lacks these files. Back up the entire evidence and working directories separately, preserving relative paths. The tracked checksums identify selected files but cannot restore them.
- Under `results/pilot-checks/`, each recording folder has an editable CSV and an `attempt-01/` with the verified SER copy and blank notes. The author will review 90 Jupiter and 140 Saturn frames and manually test 100% on each 12-frame clip in AutoStakkert! 4.0.11. No desktop automation. Keep all trials outside the registry.

## Once the author returns the checks

1. Validate worksheet columns, unique source indices, coverage and reasons. Preserve first decisions. Arrange a separate blinded check and resolve disagreements against the originals. Audit all gaps and entry/exit transitions independently of PIPP. Record a complete index ledger with no unresolved decisions. Historical counts and the 12-pixel screen cannot define eligibility.
2. Read notes, screenshots, sessions and logs. Inspect any TIFF pixels, precision, dimensions, orientation and clipping. Check effective settings and separate requested, valid, selected and contributing counts. If the clip is too short, propose a bounded longer control for approval. If evidence is missing, report exactly what remains unknown. The short trials cannot establish full inclusion or percentage rounding.
3. Review findings with the author. Test the bounded conversion below on edge and interior cases before extending it across each recording. Reconcile every output to one eligible source in order, without losses, extras or substitutions. Compare each valid cropped channel sample to the independently decoded source after recorded translations. Check padding and clipping separately. Retain hashes, settings, versions and exceptions. Stop on unresolved discrepancies.
4. Obtain explicit approval before generating six unsharpened RGB16 TIFFs per target (5, 10, 25, 50, 75, 100%) plus separate repeat 100% controls. Verify counts, identities, reference reproducibility and comparable geometry. Register one reference per recording. Verify detail and uniform illuminated noise ROIs across variants before inspecting scores. Follow the [readiness checklist](PILOT_READINESS.md).
5. Before main analysis, complete the [pilot acceptance criteria](PILOT_STUDY.md#criteria-for-starting-the-main-experiment), including metric validation, performance and cancellation checks, recording/session summaries and author approval. Resolve remaining acquisition metadata, ROI rules and main percentages. One recording per planet cannot establish session repeatability.

## Storage plan for testing

Stream one recording at a time. Decode the full frame in memory with fixed, logged range and matrix, then extract an integer moving window without interpolation. Log the original index, origin and padding mask. Test this proposed window separately because a fixed central crop misses the drift. Exclude padding from measurements. At six bytes per pixel, 8,760 frames would need about 406 GiB at 3840 × 2160, versus 12.8 GiB at 512 × 512 plus 9.8 GiB at 448 × 448 before exclusions. Reserve additional space for outputs and logs. If needed, assemble verified ordered windows in bounded batches into one input. Avoid independent automatic PIPP thresholds per batch. Retain one audited PIPP output per target and preserve previous attempts.

## Outstanding research work

Both interfaces use [run_diagnostics](../src/astronomical_frame_selection/runs.py) and the [two implemented diagnostics](../src/astronomical_frame_selection/analysis/diagnostics.py). These are arithmetic means of stored red samples in ADU across the entire stack (`diagnostic.stack_red_mean`) and verified detail rectangle (`diagnostic.detail_red_mean`). They check data flow. Neither measures scientific image quality. Comparisons, descriptive statistics, session aggregation, Pareto dominance and recurrence are implemented analysis operations. Synthetic test metrics do not validate scientific criteria.

The [M11 acceptance criteria](IMPLEMENTATION_PLAN.md#m11--versioned-windows-release) cover release installation and synthetic CLI and desktop checks. Scientific metric implementation and validation remain separate research tasks. All [scientific candidates](PILOT_STUDY.md#candidate-metrics-and-validation) remain unimplemented in the released application and require validation.

| Purpose | Proposed candidate | Check before adoption |
|---|---|---|
| Sharpness | Laplacian variance or smoothed mean squared gradient | Blur and noise separately and together |
| Local contrast | Median of the within-window ratios of standard deviation to mean | Window scale, low means and controlled contrast |
| On-object and optional sky noise | Wavelet detail MAD | Known noise, residual texture, padding and black clipping |
| Relative color stability | R/G and B/G changes against 100% | Encoding, denominator and comparable illuminated areas |

No new metric is needed to generate or inspect stacks. Full-recording conversion may require a separate bounded preparation and audit tool. Before scientific scoring, agree trial definitions, implement and test candidates, then evaluate them on controlled perturbations and actual pilot ROIs. Only use scientific Pareto fronts when sharpness and on-object noise are available throughout. No scientific metric is approved yet.

## Registry check

The [registry template](pilot/registry.template.json) is empty. With the local evidence present, run the following from the repository root after locked installation.

```powershell
.\.venv\Scripts\afs.exe validate --registry results/feasibility-20261214/pilot.json --all
```

At handover the working registry has two recordings, twelve missing variants and two missing ROI reviews. These fourteen findings are expected at this stage. Recheck them when adding actual data. Preserve any separate local thesis edits during subsequent work.
