# Project Instructions

This Python project supports a master's thesis on how frame-selection methods and parameters affect the quality of astronomical images produced by stacking.

## Code and design

- Write source code, identifiers, comments, docstrings, and code documentation in English.
- Follow SOLID, KISS, DRY, and YAGNI. Keep the architecture as simple as the current requirements allow.
- Use type hints and clear, descriptive names. Keep the implementation modular, extensible, and independently testable.
- Consult the thesis author before making significant architectural or research methodology decisions.

## Project documentation

- Before making significant architectural or methodological decisions, consult the relevant files indexed in [README.md](README.md), especially the requirements, research methodology, experiment protocol, pilot plan, decision log, and open questions.
- After consulting the thesis author, record significant decisions and their rationale in [the decision log](docs/DECISION_LOG.md) and update the affected requirements or research documents. Keep confirmed decisions, candidates, and unresolved questions distinguishable.

## Scientific integrity and reproducibility

- Prioritize mathematical and scientific correctness. Document the algorithms and formulas used, including their assumptions, variables, and units where applicable.
- Record the input dataset identifiers, code version, software environment, experiment parameters, and random seeds where applicable. Keep enough information to rerun each experiment and trace its outputs to its inputs.
- Treat original research data as read-only. Write derived data and experiment outputs to separate locations.
- Never fabricate results, sources, or scientific publications. Cite only sources whose existence and relevant claims can be verified.

## Verification and version control

- Run the relevant tests after changing code. Report the test outcomes and any checks that could not be run.
- Obtain the thesis author's explicit approval before committing or pushing changes.
- Summarize completed changes and verification results concisely.
