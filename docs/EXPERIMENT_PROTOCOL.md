# Experiment protocol

## 1. Acquire and register source recordings

The main plan covers the Moon, Jupiter and Saturn with the same camera and telescope and planned consistent settings. The current pilot covers Jupiter and Saturn only. Exclude the old lunar material. Keep original data read-only. Distinguish pilot from main-study recordings before collecting results. For each recording, record the object, session and recording IDs, source file identifier or path, capture date and time, equipment and optical configuration, ISO, exposure time, FPS, and original frame count. Record unavailable information as missing. Capture configuration changes as deviations.

## 2. Run PIPP

For the pilot, keep Jupiter DSCF5602 and Saturn DSCF5574 separate from the main study. The operator recorded the entire drift including empty and partial views. Assess visibility in the original field before crop or centering. Record each source index or range as absent, partial, fully contained or unresolved, with review evidence for doubtful boundaries, gaps and detector disagreements. Include Saturn’s rings. Exclude absent and partial frames. Retain all fully contained frames regardless of quality. For these two recordings, apply [D24](DECISION_LOG.md). Use the single reviewer’s targeted follow-up where available and the first pass elsewhere. Exclude residual uncertainty from the primary pool under its own reason code. No independent reviewer session took place. Retain the source audit below before freezing the pool.

Disable quality estimation, rejection by quality, sorting, weighting and frame dropping in PIPP. Treat detection as a proposal. Review missed targets, compare against independent source tracking and check faint or blurred frames. Preserve order and map source indices to intermediate indices. Reconcile decoded count with absent, partial, unresolved and eligible counts. Compare the intermediate with the eligible set, including duplicates. Reject a processing attempt that loses eligible frames or clips a complete target. Preserve versions, settings, counts, logs, channel precision and conversion evidence. See the [technical checks](PILOT_FEASIBILITY.md).

## 3. Generate stack variants in AutoStakkert!

1. Use the same PIPP output and frame-selection method for all percentages of a recording.
2. Change only the retained percentage within a recording. Reuse shared settings across recordings where practicable. Document justified adjustments such as crop or alignment-point arrangement. If a configuration changes, regenerate the full set from the affected recording.
3. Record the AutoStakkert! version, settings, intended percentages, frame pool entering stacking, and actual selected frame count where available. Require 100% to include every technically eligible frame from the source audit. Check for additional limits, exclusions and alignment failures. Keep selected and contributing counts separate when reported. Verify any difference between implied and reported counts rather than inventing a count or rounding rule.
4. Export the primary results as unsharpened, otherwise unprocessed color TIFFs. Use identical color-processing settings without independent automatic color corrections for individual variants. Keep derived TIFFs, logs, and reports separate from the source MOV data.

The verified example profile is an uncompressed, single-image RGB TIFF, 448 × 448 pixels, with three unsigned 16-bit samples per pixel. The dimensions describe the Saturn example. The main input requirement is color TIFF in this profile with dimensions appropriate to the data. Defer lunar compatibility checks until a separate acquisition is approved.

## 4. Maintain the experiment registry

Maintain one structured, manually edited JSON registry under the agreed [data contract](DATA_FORMATS.md#experiment-registry). The hierarchy is object, observing session, recording, and stack. Capture the metadata from steps 1–3, dataset role (pilot or main), version identifiers, preprocessing and stacking configuration or references, data paths or identifiers, nominal and actual counts, ROI coordinates and basis stack, validation status, deviations and exclusions. For measurements, associate the registry with the application version, resolved metric configuration, software environment, and run identity. Record any random seed used for synthetic perturbations or other stochastic steps. Preserve logs or configuration files where available. Missing entries carry explicit missing status and, when useful, the reason.

## 5. Verify the stacks and define ROI

Check membership against the configured percentages, file integrity and format, and common pixel dimensions. Use overlays to verify object position and scale and that the ROI cover the same structures in all variants. Choose detail and on-object noise ROI manually, plus a background ROI when usable. Make the selection once before examining comparative metric results, normally on the 100% stack. Save the coordinates and the stack used for selection. Follow the [ROI methodology](RESEARCH_METHODOLOGY.md#measurement-and-roi).

If the geometry is inconsistent, first regenerate the whole recording set using common settings. Additional Python registration is optional and contingent on pilot evidence. Any interpolation can affect sharpness and noise and would require an approved, documented procedure before use.

## 6. Run analysis and export

Load the registry and stack files through the GUI or CLI. Validate inputs and confirm ROI verification. Compute the approved measurements and retain valid absolute values. Compute reference changes only when the corresponding 100% result is available and valid. Perform the complete-set descriptive and Pareto summaries as specified in the methodology. Export measurements and statuses in CSV, publication figures in PNG and vector PDF, and run configuration, version, and validation results in JSON. Include the applicable IDs, percentages, units, sample counts, and missing-data markers. Save run results, warnings, errors, and exclusions separately from the original observations.

## Incomplete sets and exclusions

| Condition | Handling |
| --- | --- |
| Missing, unreadable, unsupported, or incompatible stack | Record the affected variant and its reason. Continue processing other valid data. Withhold the recording from main complete-set analysis and aggregate Pareto summaries until verified complete. |
| Missing 100% stack, valid ROI already saved | Use the saved ROI after checking applicability. Retain absolute metrics for auxiliary analysis. Omit changes and color stability against the missing reference. |
| Missing 100% stack, no saved ROI | Choose ROI manually on another available stack before measurement. Record the chosen stack and incomplete-set status. Use results only in auxiliary analysis. If 100% is later added, verify the ROI across the resulting full set before admitting the recording to the main analysis. |
| No suitable background or an individual metric fails | Record the affected metric as missing and explain why. Keep other valid metrics. A missing background or other supplementary metric does not itself invalidate a verified stack or Pareto result. |
| Required Pareto metric missing at any configured percentage | Retain other valid measurements. Exclude the recording from the combined Pareto summaries because its full front cannot be computed on comparable inputs. |
| Unresolved inconsistency in ROI coverage or image geometry | Flag the affected comparison and attempt regeneration. Use only results whose regions and measurement basis have been verified. |

Use the [pilot](PILOT_STUDY.md) to define final quantitative acceptance or exclusion thresholds where needed. Keep enough input identifiers, recorded settings, approved metric definitions, environment information, and logs for another run to reproduce the experiment.
