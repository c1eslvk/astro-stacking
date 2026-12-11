# Project status

Updated 11 December 2026.

| Area | Status |
|---|---|
| Thesis synchronization | Initial English drafts cover Chapters 1–5. Chapter 6 documents the repository and test-discovery baseline. Chapters 7–9 await experimental evidence. |
| Application | Revision `4e0fa33` contains the development scaffold and the approved architecture. The checked-out project has no application package or registered CLI or GUI entry point. The existing pytest environment previously collected zero tests. |
| Pilot and main study | Both remain pending. The pilot will inform final processing settings, metric choices, region rules and repeatability conventions before main analysis. |
| Title | The approved experiment varies one retained frame percentage under one fixed selection method. The working title still refers to multiple methods and parameters. Final wording remains with the author and supervisor (O01). |

[Writing status](thesis/WRITING_STATUS.md) · [Thesis update queue](thesis/UPDATE_QUEUE.md) · [Open decisions](docs/OPEN_QUESTIONS.md)

## M01 · Installable package and domain records

**Awaiting author approval to start.** Establish the approved package boundary in the existing Python 3.12 and uv project. Configure the installable `src/astronomical_frame_selection/` package and create `domain.py` with the initially needed identifiers, outcomes, findings and eligibility records. Add repository-level tests for these records.

**Acceptance.** Import the installed domain in a core environment, verify that it has no GUI dependency, and pass focused tests for identifiers, finite values, valid zero and structured unavailability. Run the relevant lint and formatting checks. The milestone ends at the tested package and domain boundary. Registry ingestion begins in M02.

[Approved implementation plan](docs/IMPLEMENTATION_PLAN.md#m01--installable-package-and-domain-records) · [Architecture](docs/ARCHITECTURE.md#components-and-dependencies) · [Data contracts](docs/DATA_FORMATS.md#metrics-findings-and-eligibility)
