# Project status

Updated 11 December 2026.

| Area | Status |
|---|---|
| Thesis synchronization | Initial English drafts cover Chapters 1–5. Chapter 6 documents the repository and test-discovery baseline. Chapters 7–9 await experimental evidence. |
| Application | M01 was committed at `b109850`. M02 adds registry input and inspection in the working tree based on that revision. M03 awaits separate approval. |
| Pilot and main study | Both remain pending. The pilot will inform final processing settings, metric choices, region rules and repeatability conventions before main analysis. |
| Title | The approved experiment varies one retained frame percentage under one fixed selection method. The working title still refers to multiple methods and parameters. Final wording remains with the author and supervisor (O01). |

[Writing status](thesis/WRITING_STATUS.md) · [Thesis update queue](thesis/UPDATE_QUEUE.md) · [Open decisions](docs/OPEN_QUESTIONS.md)

## M01 · Installable package and domain records

**Complete, committed and pushed** at `b109850`. Package version 0.1.0 uses the uv build backend and has zero runtime dependencies. The [domain](src/astronomical_frame_selection/domain.py) implements scoped recording and stack identities, finite or unavailable measurements, findings and purpose-specific eligibility records.

**Verification, 11 December 2026.** On Windows with CPython 3.12.0 and uv 0.12.17, the lockfile check and locked development sync passed. The new regression test reproduced the original `OverflowError` on `10**400`. After restricting the finiteness check to floats, pytest 9.2.0 passed all 21 tests. Ruff 0.17.6 passed both repository lint and format checks. uv built a wheel from the source distribution. In a fresh environment outside the checkout containing only the installed project, isolated Python imported the domain from site-packages and verified that `10**400` remained available as an integer with its exact value. The tested wheel has SHA-256 `2692f9d51fdde22fbb028e96fd79f30e760caaa7caa3889ea5ff8b167922cb50`.

[Approved implementation plan](docs/IMPLEMENTATION_PLAN.md#m01--installable-package-and-domain-records) · [Architecture](docs/ARCHITECTURE.md#components-and-dependencies) · [Data contracts](docs/DATA_FORMATS.md#metrics-findings-and-eligibility)

## M02 · Registry input and inspection

**Implemented and verified, pending author review.** The [reader](src/astronomical_frame_selection/storage/registry.py) loads the [version-1 registry](docs/DATA_FORMATS.md#implemented-version-1), preserves recording hierarchy and missing metadata, and resolves paths and selectors. Inspection compares actual entries against role-specific expectations, checks file presence and retains every conflicting source. Structurally invalid input produces diagnostics. An incomplete recording can be inspected alongside a complete one.

**Verification, 11 December 2026.** All 89 tests passed on Windows with CPython 3.12.0, including 68 [registry cases](tests/test_registry.py), with zero skips. Regression tests reproduced all three M02 review findings before correction. Inspection now retains conflicting entries for identical paths, relative aliases and hard links. The four recording frame counts accept nonnegative integers and null. Exact decimal percentage checks preserve values immediately below 100 as separate variants and reject values above 100. Locked sync, lockfile consistency, Ruff lint and repository formatting passed. A fresh core installation of the wheel built from the source distribution read the documented JSON example outside the checkout. It reported five absent pilot variants and the missing reference file at its registered path. Tested wheel SHA-256 `8d3022ced17229f4d58713a856688e063edead2ddd90008fece67bda30e68b07`. Inputs were synthetic. TIFF profile, pixel and ROI checks belong to M03.

**Next action.** M02 is ready for author approval to commit.
