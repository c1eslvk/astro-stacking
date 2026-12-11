# Writing plan

Writing order is independent of chapter numbering. Work within each numbered stage can proceed together after the author reviews the structure. Read [the draft assessment](DRAFT_REVIEW.md) and [source notes](sources/SOURCE_NOTES.md) alongside each brief. “Ready” applies to confirmed scope only.

See the [figure and equation plan](figures/FIGURE_PLAN.md), [table plan](tables/TABLE_PLAN.md) and [literature verification queue](sources/UNVERIFIED_REFERENCES.md) for caption briefs, source requirements and research tasks.

## 1. Introduction

### [1.1 Research problem and scope](01-introduction/1-1-research-problem-and-scope.md)

Frame the within-recording question and the value of a reproducible measurement workflow. Introduce the three targets and one varied parameter.

- **Adapt** Draft introduction, paragraphs 2–5. Remove the suggestion that the method itself varies.
- **Literature, evidence and dependencies** Project overview and accepted questions. Add a verified observation study from 2.4.
- **Planned illustrations or equations** None.
- **Writing stage** 4.

### [1.2 Objectives and contributions](01-introduction/1-2-objectives-and-contributions.md)

State the scientific and software objectives separately. Reserve claims of delivered contributions for final revision.

- **Adapt** Draft introduction, last paragraph, and 4.3 deliverables.
- **Literature, evidence and dependencies** Requirements and decision log now. Reconcile title with author and supervisor (O01) and revisit contributions after chapter 7.
- **Planned illustrations or equations** None.
- **Writing stage** 4.

## 2. Theoretical background and related work

### [2.1 Image formation and atmospheric seeing](02-theoretical-background-and-related-work/2-1-image-formation-and-atmospheric-seeing.md)

Relate diffraction, sampling, turbulence and exposure duration to the point spread function. Distinguish exposure time from frame interval.

- **Adapt** Draft 2.1, first two paragraphs. Replace the vague account of Fried’s criterion.
- **Literature, evidence and dependencies** Optics and sampling reference still needed. Inspect limits of the short-exposure model in Fri78 and the observations in Bal08.
- **Planned illustrations or equations** fig-seeing
- **Writing stage** 1.

### [2.2 Frame ranking, registration and stacking](02-theoretical-background-and-related-work/2-2-frame-ranking-registration-and-stacking.md)

Distinguish source-frame scoring, retention, alignment and combination. Explain local displacement of extended features and the ideal signal-to-noise scaling of a mean.

- **Adapt** Draft 2.2–2.3. Retain the frame-count illustration only with an explicit eligible pool.
- **Literature, evidence and dependencies** Law06 and Smi09 for stellar selection. Seek resolved-target registration, image sampling and detector-noise references. Verify effects of interpolation and covariance.
- **Planned illustrations or equations** fig-stack, eq-stack
- **Writing stage** 1.

### [2.3 Measurement of stacked-image quality](02-theoretical-background-and-related-work/2-3-measurement-of-stacked-image-quality.md)

Define sharpness proxies, scale-dependent contrast, residual noise and relative color stability. Explain how texture and quantization can bias estimates.

- **Adapt** Draft 3.3, final paragraph, and 4.1. Move operator rationale here.
- **Literature, evidence and dependencies** Per13, Peli1990, DonohoJohnstone1994 and skimage023. Find evidence on textured astronomical regions and transfer functions. Keep implementation parameters in 4.2.
- **Planned illustrations or equations** eq-metrics
- **Writing stage** 1.

### [2.4 Related studies and research gap](02-theoretical-background-and-related-work/2-4-related-studies-and-research-gap.md)

Compare target type, optics, exposure, selection fraction, registration, endpoints and replication across studies. Frame the contribution as a scoped empirical question.

- **Adapt** Draft 2.1 citations and target descriptions. Retain caveats on cross-object comparisons.
- **Literature, evidence and dependencies** Fri78, Bal08, Smi09, Law06 and Dantowitz2000. Search for directly comparable Moon, Jupiter and Saturn studies before claiming novelty.
- **Planned illustrations or equations** tbl-literature
- **Writing stage** 2.

## 3. Observational equipment and processing tools

### [3.1 Optical system and acquisition](03-observational-equipment-and-processing-tools/3-1-optical-system-and-acquisition.md)

Describe the reported optical train, tracking, drift, sampling and recording modes. Distinguish camera capability from exposure metadata.

- **Adapt** Draft 3.1 reports a Sky-Watcher 150/750 Newtonian, EQ3, Fujifilm X-T5, T2 and planned 2× Barlow for planets.
- **Literature, evidence and dependencies** Sky26 and FUJ26 for capabilities. Confirm actual hardware, effective scale, recording logs and lunar framing (O02).
- **Planned illustrations or equations** tbl-acquisition
- **Writing stage** 5.

### [3.2 Preprocessing and stack production](03-observational-equipment-and-processing-tools/3-2-preprocessing-and-stack-production.md)

Trace one MOV through PIPP and one fixed AutoStakkert! ranking to the family of unsharpened color TIFFs. Explain the boundary of the Python analysis.

- **Adapt** Draft 3.2 and 2.3. Replace proposed technical frame rejection with the documented all-frame preprocessing plan.
- **Literature, evidence and dependencies** Kra26 and archived Gar26 lead. Obtain installed versions, logs, counts, alignment and output settings, including the 100% export (O03).
- **Planned illustrations or equations** fig-stack
- **Writing stage** 5.

## 4. Research methodology

### [4.1 Questions, hypotheses and paired design](04-research-methodology/4-1-questions-hypotheses-and-paired-design.md)

State H1–H3. Define recording, session, object, shared eligible pool, controls and 100% reference. Retain paired changes at each percentage.

- **Adapt** Draft 1, 2.4 and 4.1. Replace range hypothesis and obsolete sample counts.
- **Literature, evidence and dependencies** Research methodology and experiment protocol. Lazic2010 for dependence. List 10, 25, 50, 75 and 100 percent as candidates until O04 approval.
- **Planned illustrations or equations** tbl-design
- **Writing stage** 3.

### [4.2 Regions, metrics and pilot validation](04-research-methodology/4-2-regions-metrics-and-pilot-validation.md)

Explain manual regions of interest, geometry verification and controlled perturbations. Separate detail, uniform on-object noise, usable background and color measurements. Record decisions before main analysis.

- **Adapt** Draft 3.3 proposes synthetic checks. Expand blur × noise cross-sensitivity and real-target checks.
- **Literature, evidence and dependencies** Pilot plan, candidate literature from 2.3, three independent pilot recordings (one per object). Obtain O04–O06 approval of parameters, units, invalid cases and 5% inclusion.
- **Planned illustrations or equations** fig-roi, eq-metrics, tbl-pilot
- **Writing stage** 6.

### [4.3 Descriptive and Pareto analysis](04-research-methodology/4-3-descriptive-and-pareto-analysis.md)

Plan reference differences, recording curves, session medians and across-session recurrence. Maximize detail sharpness and minimize on-object estimated noise on complete verified sets.

- **Adapt** Draft 4.2 gives a within-recording starting point. Add eligibility, denominators, ties and missingness.
- **Literature, evidence and dependencies** Lazic2010, Boyd2004 and methodology. Confirm dispersion, near-zero and agreement rules (O07). Optional inference requires supervisor consultation (O08).
- **Planned illustrations or equations** eq-change, eq-pareto
- **Writing stage** 3.

## 5. Application design

### [5.1 Requirements and component boundaries](05-application-design/5-1-requirements-and-component-boundaries.md)

Trace scientific requirements to the shared sequential Python engine, CLI and PySide6 desktop interface. Place acquisition and stacking outside the application.

- **Adapt** Draft 3.3 outlines the analysis tool. Replace its speculative dependency list.
- **Literature, evidence and dependencies** Approved requirements, architecture and decision log. Cite QtPython6 for toolkit identity. Keep a diagram labeled as designed.
- **Planned illustrations or equations** fig-components
- **Writing stage** 3.

### [5.2 Data contracts and reproducibility](05-application-design/5-2-data-contracts-and-reproducibility.md)

Trace object, session, recording, stack, saved regions, metric outcomes and run provenance. Separate valid zero, unavailable values and incomplete sets.

- **Adapt** Draft 3.3 metadata sketch and 4.3 inventory.
- **Literature, evidence and dependencies** Data formats, protocol and architecture. Use the reported Saturn TIFF as a single example. Exact fields and reason codes await O09.
- **Planned illustrations or equations** fig-data
- **Writing stage** 3.

## 6. Implementation and verification

### [6.1 Implemented workflow and interfaces](06-implementation-and-verification/6-1-implemented-workflow-and-interfaces.md)

Describe actual ingestion, measurement, batch and interface behavior. Identify divergences from chapter 5 and their approved rationale.

- **Adapt** Draft 3.3 supplies intentions only.
- **Literature, evidence and dependencies** Identifiable source revision, resolved environment, CLI run, GUI review and reproducible export. Populate after implementation milestones M01–M10.
- **Planned illustrations or equations** fig-interface
- **Writing stage** 7.

### [6.2 Verification and performance](06-implementation-and-verification/6-2-verification-and-performance.md)

Report numerical oracles, synthetic perturbations, real TIFF tests, CLI/GUI equivalence, error handling and measured resource use separately.

- **Adapt** Draft 3.3 proposes controlled perturbations. Reuse as test rationale.
- **Literature, evidence and dependencies** Testing strategy and actual test logs, pilot benchmark hardware, time, peak memory, cancellation and release checks. O10 targets remain open.
- **Planned illustrations or equations** tbl-verification
- **Writing stage** 7.

## 7. Experimental results

### [7.1 Dataset coverage and paired responses](07-experimental-results/7-1-dataset-coverage-and-paired-responses.md)

Report actual sessions, eligible recordings, exclusions and per-metric coverage. Show raw values and changes from each recording’s full-pool reference.

- **Adapt** Draft 4.1 and 4.3 supply planned deliverables only.
- **Literature, evidence and dependencies** Frozen protocol, main registry, saved regions and main run exports. Retain background/color availability and separate auxiliary incomplete sets.
- **Planned illustrations or equations** tbl-coverage, fig-response
- **Writing stage** 8.

### [7.2 Repeatability and trade-offs](07-experimental-results/7-2-repeatability-and-trade-offs.md)

Report session-level direction and magnitude for each object and the frequency of each tested percentage on eligible fronts.

- **Adapt** Draft 4.2 proposes comparing trends across sessions.
- **Literature, evidence and dependencies** Approved agreement rule, complete main-study sharpness/noise pairs, eligible numerator and denominator for each session. Include all sessions individually.
- **Planned illustrations or equations** fig-pareto, tbl-recurrence
- **Writing stage** 8.

## 8. Discussion

### [8.1 Interpretation against prior work](08-discussion/8-1-interpretation-against-prior-work.md)

Interpret H1–H3 against observed changes and effect sizes. Compare like targets, optics, settings and outcome measures.

- **Adapt** Draft 2.4 explicitly allows weak agreement.
- **Literature, evidence and dependencies** Chapters 2 and 7, including null or inconsistent patterns. Check paper-level locators before attributing differences.
- **Planned illustrations or equations** Refer to chapter 7 figures.
- **Writing stage** 9.

### [8.2 Limitations and practical implications](08-discussion/8-2-limitations-and-practical-implications.md)

Assess confounding by effective integration, seeing, drift, texture, shared frames and manual regions. Bound advice to tested settings and comparable conditions.

- **Adapt** Draft 1 and 2.1 recognize target dependence.
- **Literature, evidence and dependencies** Protocol deviations, pilot cross-sensitivity, missingness and number of independent sessions. Discuss prospective threats early, observed impact after analysis.
- **Planned illustrations or equations** Refer to coverage and pilot tables.
- **Writing stage** 9.

## 9. Conclusions and future work

### [9.1 Answers and future work](09-conclusions-and-future-work/9-1-answers-and-future-work.md)

Answer each research question at the supported level. Separate observed practical implications from follow-up proposals.

- **Adapt** Adapt draft 4.3 deliverables after checking what was achieved.
- **Literature, evidence and dependencies** Verified chapters 6–8, approved title and author review. Future work can discuss other methods outside the present experiment.
- **Planned illustrations or equations** None.
- **Writing stage** 10.

## Sequence

1. Review imaging physics, registration, noise and quality measurement.
2. Compare prior studies and delimit the empirical question.
3. Describe the approved study design, analysis and application architecture.
4. Refine the introduction against that scope.
5. Reconstruct equipment and external processing from acquisition records.
6. Document pilot evidence and approved definitions.
7. Write implementation and verification from an identifiable revision.
8. Prepare results from frozen main-study exports.
9. Interpret effects, limitations and practical implications.
10. Complete conclusions and revisit the introduction and references.
