# Research methodology

## Research questions

1. How do sharpness, local contrast, and estimated noise change as the fraction of retained frames changes within a recording?
2. Do gains in sharpness and detail accompany higher estimated noise?
3. Do the direction and magnitude of these changes repeat across recordings and sessions for the same object? How do the patterns differ among the Moon, Jupiter, and Saturn?

## Accepted working hypotheses

- **H1 — Sharpness and noise.** Within a recording, some retained percentages below 100% yield sharper detail and higher estimated on-object noise relative to the 100% stack. Assess both differences for the same percentage in the same recording.
- **H2 — Contrast.** Local detail contrast changes with the retained percentage. The direction is open.
- **H3 — Repeatability.** For a given object, the direction of sharpness and noise changes at the same percentages is similar across sessions. Report the magnitudes as well. The quantitative definition of agreement will be approved before main analysis.

Hypotheses guide the descriptive analysis. Formal significance testing is optional and requires prior consultation with the supervisor. Any inferential plan would need pre-specified comparisons and a treatment of the recording and session structure.

## Variables and experimental design

- **Independent variable.** Percentage of eligible frames retained by one fixed AutoStakkert! selection method. Generate one stack per configured percentage from the same PIPP output for each recording.
- **Primary outcomes.** Sharpness of detail, local contrast, and estimated residual noise on the object. Background noise and relative color stability are supplementary.
- **Controls.** Use the same camera and telescope and plan consistent acquisition settings. Keep PIPP and AutoStakkert! settings shared wherever practicable. Within a recording hold the entire procedure constant apart from percentage, including crop, alignment setup, output, and color handling. Record any justified across-recording deviations. Apply the same regions and analysis configuration within a recording.
- **Factors recorded for interpretation.** Object, session, recording, acquisition metadata, and departures from the common procedure. Differences among sessions and objects may reflect observing conditions and the structure being imaged.
- **Units and pairing.** One stack at a configured percentage is one measurement condition. Stack outcomes are paired within recording. Recordings are grouped by session, and sessions by object for the planned comparisons. Treat neither the stacks nor repeated ROI from a single recording as independent replicates. [Source on repeated and nested observations](REFERENCES.md#descriptive-and-hierarchical-analysis)

## Dataset and reference

Plan at least three sessions per object with three to four main recordings per object per session. Exactly three sessions per object yield 27–36 recordings, or 135–180 main-study stacks with five settings. These are planning counts. The current pilot uses two separate recordings, Jupiter DSCF5602 and Saturn DSCF5574. The older lunar recording is excluded because of its different camera. New lunar acquisition is deferred. This pilot cannot establish lunar suitability or cross-session repeatability.

The main-study candidate set is **10%, 25%, 50%, 75%, and 100%**. The pilot also tests **5%**. Freeze the final list before the main analysis and apply it throughout. Results for any later extra settings are supplementary.

Use the 100% stack of each recording as its reference for numerical changes, relative color stability, and normally ROI placement. For the untracked planetary drift recordings, let $E_r$ be the set of source frame indices in recording $r$ with the entire target inside the original raster, including Saturn’s rings. Absence and partial visibility are expected at the ends. For the two pilot recordings, membership in $E_r$ requires confirmed containment after review. Under [D24](DECISION_LOG.md), unresolved frames remain separately documented and excluded. Both passes were by one reviewer, so independent agreement cannot be assessed. Blur, noise and low contrast alone cannot remove a frame. PIPP may exclude technically invalid frames and must preserve the order of the remaining frames without quality ranking or weighting.

The denominator for nominal percentage $p$ is $N_r=|E_r|$. With $N_r>0$, the realized fraction in percent is $100 n_{r,p}/N_r$ when the selected count $n_{r,p}$ is verifiable. Do not infer this count by rounding. At 100% the selected set must equal $E_r$. Matching totals alone cannot rule out duplicates or substitutions. Withhold paired interpretation when the reference pool is unresolved. Record counts and any discrepancies as specified in the [protocol](EXPERIMENT_PROTOCOL.md). The reference is relative to that recording and workflow. The design has no calibrated ground truth for color or overall image quality.

## Measurement and ROI

Use manually selected ROI, saved once per recording before viewing comparative metric results. Check that the same structures are covered in each aligned stack. Use distinct ROI categories:

| Category | Region and interpretation |
| --- | --- |
| Detail | Illuminated, structured portions of the object for sharpness and local contrast. Avoid letting the boundary against black sky dominate. Resolved Saturn ring detail can be considered under the final ROI rules. |
| On-object noise | Relatively uniform, illuminated patches. Real fine structure and artifacts can contribute to the residual noise estimate. |
| Background noise | A suitable area outside the object when present and usable. Black-clipped backgrounds and frames without sky cannot supply a valid measurement. |
| Relative color stability | Measure changes in color in comparable illuminated regions under identical color-processing settings. Compare against the same recording's 100% stack. Preserve the lack of a color reference when interpreting results. |

The pilot will compare candidate definitions and approve exact parameters, masks, and units. See [Pilot study](PILOT_STUDY.md#candidate-metrics-and-validation) and [protocol rules for incomplete sets](EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions).

## Descriptive analysis and repeatability

1. Retain raw metric values for each stack and compute differences from 100% where a valid reference exists. Report the size and direction of changes at the tested percentages. Preserve per-metric availability and counts.
2. Show recording-level response curves. Summarize recordings within each session using median changes as the planned central measure. Show session-level summaries and their dispersion for each object, including individual session results. This prevents a session with four recordings from automatically outweighing one with three.
3. Examine both direction and magnitude across recordings within a session and across sessions for each object. Approve an agreement statistic, near-zero handling, and dispersion summaries before analyzing the main set.
4. Compare patterns across objects descriptively. Differences in absolute sharpness or contrast can reflect object detail, image scale, or ROI content. Report exclusions, coverage, and any deviations.

## Pareto analysis and interpretation

Within each complete, verified recording, **maximize detail sharpness and minimize estimated on-object noise**. A percentage is dominated if another tested percentage is at least as favorable in both criteria and strictly better in at least one. The front consists of the non-dominated variants. Require valid values for both criteria across the configured set. Keep local contrast, background noise and color stability alongside the front for interpretation. [Definition of Pareto optimality](REFERENCES.md#pareto-analysis)

Summarize how often each tested percentage is on the front within each session and how those results recur between sessions. Include the magnitude of the underlying changes. Small differences can change front membership, and many variants may remain non-dominated. There are no assigned metric weights or universal optimum. Recommend measured settings only when supported by the observed changes and their repeatability. Two favorable sampled percentages alone do not establish that the interval between them is favorable.

## Limitations and bias controls

- The selected percentage also changes the amount of data integrated into the stack. The study assesses the net effect of this selection setting, including the sharpness–noise trade-off.
- Seeing, tracking, focus, exposure, clipping, object structure, and session conditions can influence the outcomes. Common settings and within-recording comparisons reduce some sources of variation.
- Manual ROI selection and imperfect registration can change measured content. Fix regions before comparisons, verify geometry, and prefer regenerating incompatible stacks to resampling them in Python.
- Sharpness and local contrast can respond to noise as well as structure. Noise estimates can respond to texture and processing artifacts. Confirm the useful behaviors and document cross-sensitivity in the pilot.
- The modest number of sessions limits generalization. Retain counts, reasons for missing metrics, and excluded sets so any imbalance or selection effect is visible.
