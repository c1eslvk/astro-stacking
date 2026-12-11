# Project status

Updated 11 December 2026.

| Area | Status |
|---|---|
| Thesis synchronization | Initial English drafts cover Chapters 1–5. Chapter 6 documents the repository and test-discovery baseline. Chapters 7–9 await experimental evidence. |
| Application | M01 is implemented and verified in the working tree based on `89f317e`. The installable core contains the domain records. M02 awaits author approval. |
| Pilot and main study | Both remain pending. The pilot will inform final processing settings, metric choices, region rules and repeatability conventions before main analysis. |
| Title | The approved experiment varies one retained frame percentage under one fixed selection method. The working title still refers to multiple methods and parameters. Final wording remains with the author and supervisor (O01). |

[Writing status](thesis/WRITING_STATUS.md) · [Thesis update queue](thesis/UPDATE_QUEUE.md) · [Open decisions](docs/OPEN_QUESTIONS.md)

## M01 · Installable package and domain records

**Complete, pending author review.** The author approved implementation on 11 December 2026. Package version 0.1.0 uses the uv build backend and has zero runtime dependencies. The [domain](src/astronomical_frame_selection/domain.py) implements scoped recording and stack identities, finite or unavailable measurements, findings and purpose-specific eligibility records.

**Verification, 11 December 2026.** On Windows with CPython 3.12.0 and uv 0.12.17, the lockfile check and locked development sync passed. The new regression test reproduced the original `OverflowError` on `10**400`. After restricting the finiteness check to floats, pytest 9.2.0 passed all 21 tests. Ruff 0.17.6 passed both repository lint and format checks. uv built a wheel from the source distribution. In a fresh environment outside the checkout containing only the installed project, isolated Python imported the domain from site-packages and verified that `10**400` remained available as an integer with its exact value. The tested wheel has SHA-256 `2692f9d51fdde22fbb028e96fd79f30e760caaa7caa3889ea5ff8b167922cb50`.

**Next action.** M01 is ready for author approval to commit. M02 requires separate authorization.

[Approved implementation plan](docs/IMPLEMENTATION_PLAN.md#m01--installable-package-and-domain-records) · [Architecture](docs/ARCHITECTURE.md#components-and-dependencies) · [Data contracts](docs/DATA_FORMATS.md#metrics-findings-and-eligibility)
