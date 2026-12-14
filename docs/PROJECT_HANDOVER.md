# Project handover · 14 December 2026

Both manual checks are complete. Resume at [O03](OPEN_QUESTIONS.md) with the author. Agree how to handle Column Noise Correction and how to verify actual frame participation before any full series. Do not repeat the manual checks, feasibility runs or M01–M11 without a specific reason. No scientific comparison has been run. Full stack generation requires explicit author approval.

Read [project instructions](../AGENTS.md), [status](../PROJECT_STATUS.md), [D04 and D19–D24](DECISION_LOG.md), [protocol](EXPERIMENT_PROTOCOL.md), [pilot plan](PILOT_STUDY.md) and [manual results](pilot/MANUAL_CHECKS.md). The working directory is `C:/School/AHE/PracaMagisterska`. Check `git status -sb` and `git log -1 --oneline` on `main`. This documentation checkpoint follows `c435bc8` (D22). Preserve unrelated local thesis drafts and the thesis synchronization row in PROJECT_STATUS.md. Discuss significant methodology or architecture choices with the author. Keep originals read-only, write derived files separately and obtain fresh authorization for future commits and pushes.

## Software checkpoint

The author approved M11 on 13 December. Commit `1b0f7b9` contains the corrected release builder and verification record. The [Windows source release](WINDOWS_RELEASE.md) packages application revision `0a2c226`. Use that revision to reproduce the recorded ZIP.

The 14 December recheck reproduced the archive byte for byte. All 288 checkout tests and 283 packaged tests passed. The checkout includes five builder tests. Fresh Windows installations verified CLI execution without Qt, native desktop launch, reopening a CLI run and agreement across six synthetic result tables from a separate working directory. These tests establish software behavior only. Scientific metrics still require definition, implementation and evaluation.

## Decisions and local evidence

Jupiter DSCF5602 (3,810 frames) and Saturn DSCF5574 (8,760) are pilot-only. Exclude the old lunar material. The camera drifted across each planet. Include every fully visible target in the original raster, including Saturn’s rings, regardless of blur. Exclude absent or clipped targets. Preserve source order and disable PIPP quality filtering, sorting and weighting. AutoStakkert! ranks one fixed eligible pool per recording. Its 100% stack must include every eligible frame exactly once.

**D22 approves pilot tests only** of independent high-precision RGB decoding → 16-bit color SER → PIPP 2.5.9. Direct MOV trials yielded eight-bit output. Two small SER trials preserved all tested crop samples. Full-drift precision, centering, padding, threshold and window geometry remain unverified. Short-trial settings remain provisional. The main procedure is open.

- `results/feasibility-20261214/` holds `pilot.json` with the original MOV paths, `sha256.json`, corrected `*_review.csv` mappings, `blind_review/`, labeled `edge_review/`, `precision.csv` and the two cropped SERs in `pipp_20261214_091842/`. Keep labeled evidence hidden during review. See the [selected digests](pilot/feasibility-sha256.json). A clone alone lacks these files. Back up the entire evidence and working directories separately, preserving relative paths. The tracked checksums identify selected files but cannot restore them.
- Preserve both author passes and the [D24 boundary decisions](pilot/MANUAL_CHECKS.md#pilot-boundary-decisions-d24). The author cancelled the separate reviewer session. The manual review is complete. Both [short compatibility trials](pilot/MANUAL_CHECKS.md#short-clip-results) produced uncompressed RGB16 TIFFs. Contributor identities, column correction effects and full source audits remain open. No desktop automation. Keep all trials outside the registry.

## Local evidence map

All paths below are relative to the repository. The ignored results are required for an evidence audit. A fresh clone needs the original files and local directories restored separately. Do not recreate missing evidence by overwriting a previous run.

- `results/pilot-intake-20261214/inventory.json` records intake. The feasibility directory above contains the working registry, source mappings, probes, logs and trial outputs. See [investigation details](PILOT_FEASIBILITY.md).
- Under `results/pilot-checks/`, preserve both `<ID>/<ID>_decisions.csv` files. In `boundary-24/` keep `review.html`, `key.csv`, `inputs.sha256`, raw `decisions.csv` and `comparison-20261214.csv`. The latter normalizes two spelling errors only. The unused `independent-blind-review.zip` is historical. D24 supersedes the D23 separate review plan. Both passes were by MC. Inter-reviewer agreement is unavailable.
- `results/pilot-checks/boundary-D24-20261214.csv` applies the follow-up to 24 indices and the first pass elsewhere. It covers **only the 230 boundary indices**. Jupiter has 43 full, 39 partial and 8 uncertain. Saturn has 113 full, 22 partial and 5 uncertain. Only full qualifies. Five initial full decisions became uncertain. Preserve the 13 uncertain exclusions separately from clipping. No sensitivity run is authorized.
- Each `results/pilot-checks/<ID>/attempt-01/` contains the input SER, screenshots, `notes.txt` with SHA-256 digests and `AS_P100/` with matching TIFF and AS3 files. See [trial evidence and deviations](pilot/MANUAL_CHECKS.md#short-clip-results). No separate processing logs were found. Keep these controls out of the pilot registry.

## Remaining work in order

1. Agree provisional settings and the evidence required for 100% inclusion. AutoStakkert! 4.0.11 x64 recorded 12 stabilization scores per trial and 100% requested. Selected and contributing counts and identities are unknown. Both sessions used Column Noise Correction. Its effect on noise is unknown. Disabling it is a proposal awaiting author approval. Both sessions report `_quality_type Gradient` while the filenames contain `lapl4`. Report Global (Frame) and Noise Robust 4 without inferring the internal formula.
2. The 230 reviewed indices have documented inclusion decisions. Before freezing either pool, audit all gaps and entry/exit transitions independently of PIPP against original frames. Keep unresolved visibility as an explicit exclusion reason in the full index ledger. Historical counts and the 12-pixel screen cannot define eligibility.
3. Review findings with the author. Test the bounded conversion below on edge and interior cases before extending it across each recording. Reconcile every output to one eligible source in order, without losses, extras or substitutions. Compare each valid cropped channel sample to the independently decoded source after recorded translations. Check padding and clipping separately. Retain hashes, settings, versions and exceptions. Stop on unresolved discrepancies.
4. Obtain explicit approval before generating six unsharpened RGB16 TIFFs per target (5, 10, 25, 50, 75, 100%) plus separate repeat 100% controls. Verify counts, identities, reference reproducibility and comparable geometry. Register one reference per recording. Verify detail and uniform illuminated noise ROIs across variants before inspecting scores. Follow the [readiness checklist](PILOT_READINESS.md).
5. Before main analysis, complete the [pilot acceptance criteria](PILOT_STUDY.md#criteria-for-starting-the-main-experiment), including metric validation, performance and cancellation checks, recording/session summaries and author approval. Resolve remaining acquisition metadata, ROI rules and main percentages. One recording per planet cannot establish session repeatability.

## Proposed storage plan for testing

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
