# Project overview

## Background and thesis topic

The working thesis title is “Analysis of the impact of frame selection methods and parameters on the quality of astronomical images obtained using stacking.” The agreed experiment studies the retained-frame percentage under one fixed selection method. The title still mentions multiple methods and parameters. Its alignment with the approved scope remains a question for the thesis author and supervisor.

The study uses amateur observations of the Moon, Jupiter, and Saturn. PIPP prepares the MOV recordings, and AutoStakkert! ranks and aligns frames and produces stacks. A Python application evaluates the resulting images. M01–M11 are approved. [Preliminary pilot checks](PILOT_FEASIBILITY.md) cover two planetary drift recordings. PIPP excludes only verified technical failures. The 100% reference includes all fully contained target frames. Main analysis and new lunar acquisition remain pending.

## Research objectives

- Measure how retained-frame percentage affects stack sharpness, local contrast, and estimated noise under a controlled processing workflow.
- Examine the compromise between detail and noise and assess the direction and magnitude of changes across recordings and sessions.
- Compare observed patterns for the three objects and identify practically favorable **tested settings** when the observed differences and repeatability support a recommendation.
- Report background noise where measurable and relative color stability as supplementary outcomes.

## Application objectives and scope

Build a Python analysis engine with a batch CLI, then a desktop GUI for the full analysis workflow. Read the experiment registry and color TIFFs, validate inputs, manage measurement regions, compute metrics, visualize and compare outputs, and export traceable results. Windows is the primary target. The engine should remain independent of the GUI and avoid unnecessary operating-system dependencies.

## Exclusions and limitations

- The experiment varies only retained percentage. Comparisons among ranking methods, stacking methods, acquisition settings, or post-processing treatments are outside the primary study.
- MOV decoding, preprocessing, frame scoring, alignment of source frames, and stacking remain the responsibility of external software. The application ingests finished, unsharpened stacks. A processed image may illustrate the effect of post-processing separately.
- A database, parallel analysis, and GPU acceleration are outside the current scope. Formal inference and additional registration in Python are conditional extensions.
- Findings apply to the observed objects, recordings, workflow, and acquisition conditions. Object-specific image content, a limited number of sessions, and differences in observing conditions constrain generalization. The experiment does not assume a universal optimum.

## Expected deliverables

1. An approved experimental protocol and a traceable registry of source recordings, stack variants, ROI, and analysis configurations.
2. A pilot assessment of metrics, frame geometry, procedure, and performance, followed by a documented methodology approval.
3. An analysis engine and CLI, followed by the desktop GUI described in [Requirements](REQUIREMENTS.md).
4. Research exports, publication-ready figures, and a descriptive analysis of the comparison and its limitations.
5. The thesis, organized using the provisional [Thesis outline](THESIS_OUTLINE.md).

See the [Decision log](DECISION_LOG.md) for the rationale and [Open questions](OPEN_QUESTIONS.md) for decisions still pending.
