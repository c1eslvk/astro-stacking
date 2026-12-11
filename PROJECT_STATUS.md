# Project status

Updated 11 December 2026.

| Area | Status |
|---|---|
| Thesis synchronization | Initial English drafts cover Chapters 1–5. Chapter 6 documents the repository and test-discovery baseline. Chapters 7–9 await experimental evidence. |
| Application | M01–M03 are committed. M04 implements individual-stack metric execution in the working tree based on M03 (`2a948e0`). M05 awaits separate approval. |
| Pilot and main study | Both remain pending. The pilot will inform final processing settings, metric choices, region rules and repeatability conventions before main analysis. |
| Title | The approved experiment varies one retained frame percentage under one fixed selection method. The working title still refers to multiple methods and parameters. Final wording remains with the author and supervisor (O01). |

[Writing status](thesis/WRITING_STATUS.md) · [Thesis update queue](thesis/UPDATE_QUEUE.md) · [Open decisions](docs/OPEN_QUESTIONS.md)

## M01 · Installable package and domain records

**Complete, committed and pushed** at `b109850`. Package version 0.1.0 uses the uv build backend and has zero runtime dependencies. The [domain](src/astronomical_frame_selection/domain.py) implements scoped recording and stack identities, finite or unavailable measurements, findings and purpose-specific eligibility records.

**Verification, 11 December 2026.** On Windows with CPython 3.12.0 and uv 0.12.17, the lockfile check and locked development sync passed. The new regression test reproduced the original `OverflowError` on `10**400`. After restricting the finiteness check to floats, pytest 9.2.0 passed all 21 tests. Ruff 0.17.6 passed both repository lint and format checks. uv built a wheel from the source distribution. In a fresh environment outside the checkout containing only the installed project, isolated Python imported the domain from site-packages and verified that `10**400` remained available as an integer with its exact value. The tested wheel has SHA-256 `2692f9d51fdde22fbb028e96fd79f30e760caaa7caa3889ea5ff8b167922cb50`.

[Approved implementation plan](docs/IMPLEMENTATION_PLAN.md#m01--installable-package-and-domain-records) · [Architecture](docs/ARCHITECTURE.md#components-and-dependencies) · [Data contracts](docs/DATA_FORMATS.md#metrics-findings-and-eligibility)

## M02 · Registry input and inspection

**Complete, committed and pushed** at `5e773e5`. The [reader](src/astronomical_frame_selection/storage/registry.py) loads the [version-1 registry](docs/DATA_FORMATS.md#implemented-version-1), preserves recording hierarchy and missing metadata, and resolves paths and selectors. Inspection compares actual entries against role-specific expectations, checks file presence and retains every conflicting source. Structurally invalid input produces diagnostics. An incomplete recording can be inspected alongside a complete one.

**Verification, 11 December 2026.** All 89 tests passed on Windows with CPython 3.12.0, including 68 [registry cases](tests/test_registry.py), with zero skips. Regression tests reproduced all three M02 review findings before correction. Inspection now retains conflicting entries for identical paths, relative aliases and hard links. The four recording frame counts accept nonnegative integers and null. Exact decimal percentage checks preserve values immediately below 100 as separate variants and reject values above 100. Locked sync, lockfile consistency, Ruff lint and repository formatting passed. A fresh core installation of the wheel built from the source distribution read the documented JSON example outside the checkout. It reported five absent pilot variants and the missing reference file at its registered path. Tested wheel SHA-256 `8d3022ced17229f4d58713a856688e063edead2ddd90008fece67bda30e68b07`. Inputs were synthetic. TIFF profile, pixel and ROI checks belong to M03.

## M03 · TIFF decoding and ROI checks

**Implemented and verified, pending author review.** The [TIFF reader](src/astronomical_frame_selection/storage/tiff.py) inspects headers and decodes exact read-only RGB16 pixels on demand. [Recording inspection](src/astronomical_frame_selection/storage/inspection.py) checks dimensions and saved rectangle bounds, retains stack-specific findings, and verifies that the recorded manual review matches the ROI and reviewed TIFFs. The [data contract](docs/DATA_FORMATS.md#tiff-and-roi) describes the scope digest and recording fields.

**Verification, 11 December 2026.** All 145 tests passed on Windows with CPython 3.12.0, including 56 [M03 cases](tests/test_tiff_roi.py), with zero skips. Eleven regression cases reproduced the three review findings before correction. The updated suite checks metadata overlap in classic TIFF and BigTIFF, linked metadata directories, valid pixels preceding a directory, multiple logical images in one directory and dangling next-directory pointers. An incomplete recording requires an available named ROI basis before a review digest can be issued. Re-anchoring to an available alternate stack permits renewed review. The suite also covers exact non-square RGB16 samples, separate and contiguous channels, strips and tiles, byte order, geometry, rectangle membership and invalidation after file or ROI changes.

Locked sync, lockfile consistency, Ruff lint and formatting passed. A fresh core installation with NumPy 2.5.5 and tifffile 2026.11.26 imported the wheel outside the checkout, decoded all samples of a 5 × 2 RGB16 fixture exactly, and rejected the same file after its pixel offset was redirected into its header. Tested wheel SHA-256 `c4ab9967f720c5169b633dfdb49674a9f2d1277673cc85487409dec0e9e71f6c`. Representative observational exports, scientific ROI suitability and the cost of hashing await pilot evidence.

M03 was committed and pushed at `2a948e0`.

## M04 · Metric execution for an individual stack

**Implemented and verified, pending author review.** The [metric executor](src/astronomical_frame_selection/analysis/metrics.py) resolves implementation IDs and effective parameters and produces whole-stack or per-region measurements. The [contract](docs/DATA_FORMATS.md#measuring-an-individual-stack-m04) specifies sample conversion, units, region identity and local failure handling.

**Verification, 11 December 2026.** On Windows with CPython 3.12.0, all 163 tests passed with zero skips, including 18 [M04 cases](tests/test_metrics.py). Three regressions reproduced the execution-boundary defect before correction. Hand-assembled selections containing an invalid later parameter, duplicate ID or no entries now produce zero metric calls. On both a synthetic array and a decoded TIFF, the callback checked all 18 RGB channel values in a three-column, two-row interior rectangle against hand-written expectations. Numerical tests confirmed the endpoint difference −65,535 and squared difference 4,294,836,225. Locked sync, lockfile consistency, Ruff lint and formatting passed. All 18 M04 cases passed independently outside the checkout against the wheel built from the source distribution. Tested wheel SHA-256 `55ea3ac630f4f50de3c1cc5cd3c2079bf2943b64c0ad44f85c423cce154aacfa`.

**Next action.** M04 is ready for author approval to commit.
