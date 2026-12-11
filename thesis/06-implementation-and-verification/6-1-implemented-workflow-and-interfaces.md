# 6.1 Implemented workflow and interfaces

**Repository baseline, 11 December 2026.** Revision `4e0fa33` contains the project metadata, a Python 3.12 requirement, a development dependency lockfile, and configuration for pytest and Ruff. The project is configured with `package = false` and an empty runtime dependency list. The inspected checkout has no application package, registered command-line or desktop entry points, or saved application run. The verified baseline is the development scaffold. Chapter 5 describes the approved design.

The implementation plan sequences the analytical engine and command-line interface (CLI) before the desktop graphical user interface (GUI). The table identifies the evidence needed before each component can be described as implemented.

| Scope | Evidence pending |
|---|---|
| Package and runtime | Installable source revision and resolved runtime dependencies. Record the Python version, lockfile identity and any approved departures from the Chapter 5 design. |
| Registry, TIFF and regions of interest | Source locations and a recorded run that loads the registry, preserves full-precision samples and associates validated regions with the corresponding stack set. |
| Measurement and batch analysis | A reproducible run that identifies the metric implementations and parameters, pairs each eligible recording with its own 100% stack and records comparisons, eligibility and summaries. Label synthetic and pilot inputs by role. |
| Command-line interface and exports | Invocation through the installed entry point, with the input identifier, output location, run record and example tables or figures from that run. |
| Desktop interface | An identifiable build and a recorded walkthrough of stack review, region persistence, analysis and reopening an existing run. Add a screenshot only when one can be captured from the actual application. |

Describe each component against the milestone acceptance criteria and link the account to its source revision and recorded run. Any deviation should carry its approved rationale and relevant effect on measurement or reproducibility. [Implementation plan](../../docs/IMPLEMENTATION_PLAN.md) · [Approved architecture](../../docs/ARCHITECTURE.md)
