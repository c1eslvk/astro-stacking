# Pilot study plan

## Purpose and dataset

The author approved Jupiter DSCF5602 and Saturn DSCF5574 for this pilot on 14 December 2026. Both are pilot-only. Exclude the earlier lunar recording entirely because it used a different camera. New lunar acquisition is deferred. The [technical investigation and operator procedure](PILOT_FEASIBILITY.md) precede full generation. The author approved high-precision RGB decoding, 16-bit color SER and PIPP for pilot testing only (D22). The [manual checks](pilot/MANUAL_CHECKS.md) are complete. Verify full-recording retention and precision before accepting the pipeline.

The pilot evaluates feasibility, repeatability of processing, scientific suitability of candidate measurements, Pareto analysis and report generation. Preserve unexpected and negative findings. Do not optimize the procedure for a preferred percentage or draw main-study conclusions.

Produce pilot stacks at **5%, 10%, 25%, 50%, 75%, and 100%**. The 5% variant probes behavior under aggressive selection. For the main study, the baseline remains 10%, 25%, 50%, 75%, and 100%, subject to author approval after the pilot.

## Processing and ROI checks

- Audit original-field visibility under [D04 and D20](DECISION_LOG.md). Separate technical rejection from quality ranking and require all eligible frames at 100%. Check the mapping through PIPP and AutoStakkert! and investigate unreported losses. Record versions, settings, and actual output types.
- Inspect image dimensions, object position and scale, and coverage of the same structures by each saved ROI in every variant. Check whether a common crop and alignment-point procedure works for each object. Regenerate incompatible sets before considering software registration.
- Verify that the application reads the TIFFs with the expected channel layout and numeric precision and that viewing settings do not change measurement inputs. Check whether usable sky is present. Defer lunar geometry checks.
- Check the ability to select structured detail areas and sufficiently uniform illuminated patches, and whether the same ROI remain valid across the most aggressive selections. Document any rejected region or compromised measurement.

## Candidate metrics and validation

The following implementations are **candidates**, pending author approval. They do not fix software dependencies or algorithm parameters.

| Measurement | Candidates and checks |
| --- | --- |
| Detail sharpness | Compare variance of the Laplacian, named in the initial thesis draft, with mean squared gradient magnitude after slight fixed smoothing. Evaluate sensitivity to blur, noise, and the loss of fine detail caused by smoothing. |
| Local contrast | Evaluate a measure based on local standard deviation divided by local mean, summarized by the median across valid windows. Assess window scale, response to contrast changes, and handling of very dark regions. The cited work by Peli motivates local, scale-aware measurement and defines a different specific metric. |
| On-object and background noise | Evaluate a wavelet-detail estimator using median absolute deviation (MAD). Test known noise levels in synthetic images and compare behavior in uniform and structured regions. Assess residual texture, artifacts, and the effect of black clipping on estimates. |
| Relative color stability | Consider changes in R/G and B/G relative to 100% over comparable illuminated areas. Check aggregation, denominator handling, and sensitivity to intensity encoding. Specify a consistent intensity representation for the main metrics after checking what the TIFF exports encode. |

Use controlled test images with independently adjustable blur, noise, and local contrast. Also combine blur and noise to test whether a noisier, blurrier image can receive a higher sharpness score. Record how perturbations are generated, any random seeds, the expected response, and observed deviations. Use the pilot stacks to check whether the metrics remain interpretable on these planetary images.

## Performance benchmark

Run on the target Windows desktop with an AMD Ryzen 7 7800X3D, 32 GB RAM, and an NVIDIA RTX 4070 Ti. The initial benchmark uses sequential CPU analysis. Record image sizes and counts, software and metric configuration, elapsed time for one recording and a representative batch, and peak memory. If the measured batch is smaller than the planned dataset, label its size and report the full-dataset benchmark separately once available. Label this pilot as planetary only. Check GUI responsiveness, progress, and cancellation when the interface is available. Goals are roughly a dozen or so seconds at most per recording and a few minutes for a full batch. Set acceptance limits and consider optimization only from measurements.

## Criteria for starting the main experiment

Before starting the main analysis, document evidence from the pilot and obtain the author's approval for:

1. The final processing and ROI procedures, treatment of deviations, and suitability of the TIFF exports.
2. The final metrics, formulas, assumptions, units, parameters, and handling of invalid or unavailable values.
3. The final selection percentages, the reference stack procedure, and validation rules.
4. The descriptive measures of dispersion and agreement across recordings and sessions and any pre-specified optional inferential analysis agreed with the supervisor.
5. The benchmark findings and any justified performance targets or architecture changes.

Record decisions and rationales in the relevant documents and [decision log](DECISION_LOG.md), and retain evidence separately from the main dataset. See [Open questions](OPEN_QUESTIONS.md).
