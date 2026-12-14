# Project status

Updated 14 December 2026.

| Area | Status |
|---|---|
| Thesis synchronization | Initial English drafts cover Chapters 1–5. Chapter 6 documents the repository and test-discovery baseline. Chapters 7–9 await experimental evidence. |
| Application | M01–M10 approved through `0a2c226`. The author approved M11 on 13 December 2026 after [corrective verification](#m11-corrective-verification). |
| Pilot and main study | [Preliminary investigation](docs/PILOT_FEASIBILITY.md) complete for Jupiter DSCF5602 and Saturn DSCF5574. High-precision RGB → 16-bit color SER → PIPP approved for pilot trials only (D22). Full pilot generation is on hold. The previous lunar recording is excluded. Main analysis has not begun. |
| Title | The approved experiment varies one retained frame percentage under one fixed selection method. The working title still refers to multiple methods and parameters. Final wording remains with the author and supervisor (O01). |

[Writing status](thesis/WRITING_STATUS.md) · [Thesis update queue](thesis/UPDATE_QUEUE.md) · [Open decisions](docs/OPEN_QUESTIONS.md)

## Pilot handover · 14 December 2026

The [D24 boundary review](docs/pilot/MANUAL_CHECKS.md#pilot-boundary-decisions-d24) is complete for 230 indices. Both passes were by the author. The separate independent session was cancelled. Of the 230 reviewed frames, 156 were full, 61 partial and 13 uncertain. Only full qualifies under D24. Both [short compatibility trials](docs/pilot/MANUAL_CHECKS.md#short-clip-results) produced uncompressed RGB16 TIFFs. Next, agree the column correction setting and evidence for contributor counts and identities with the author (O03). Full source audits and separate approval for pilot generation remain outstanding. See the [handover](docs/PROJECT_HANDOVER.md) for subsequent checks. M01–M11 are complete. Both interfaces run diagnostic red means only. Scientific candidates require separate implementation and validation.

## Pilot intake · 14 December 2026

The author confirmed untracked drift acquisition and [revised technical eligibility](docs/DECISION_LOG.md). Independent decoding recovered 3,810 and 8,760 frames. Historical PIPP outputs preserve the interior transit but require boundary review. Direct PIPP MOV probes produced eight-bit SER. Independently prepared 16-bit SER retained exact cropped samples in 24 trial frames. See the [technical record](docs/PILOT_FEASIBILITY.md) for limits and evidence.

The local registry contains the two approved pilot recordings, no stacks and no verified regions. Validation reported the expected twelve missing variants and two missing region selections. Full processing needs verification of full-recording precision, original-frame eligibility and AutoStakkert! selection and count evidence. No new stacks or scientific results were produced.

## Pilot preparation · 13 December 2026

The [registry template](docs/pilot/registry.template.json) configures the six pilot percentages with no assigned recordings. The [worksheet](docs/pilot/RECORDING.md) provides intake and stack entries. A temporary synthetic check using `afs validate --all` at `1b0f7b9` read the empty template, then all 18 generated TIFF headers across three recordings. It reported three missing ROI selections and detected a removed 5% entry even with all remaining headers readable. This verified template compatibility only. The released CLI and GUI provide diagnostics. Scientific candidate definitions, implementation and evaluation remain pending.

## M01 · Installable package and domain records

**Complete, committed and pushed** at `b109850`. Package version 0.1.0 uses the uv build backend and has zero runtime dependencies. The [domain](src/astronomical_frame_selection/domain.py) implements scoped recording and stack identities, finite or unavailable measurements, findings and purpose-specific eligibility records.

**Verification, 11 December 2026.** On Windows with CPython 3.12.0 and uv 0.12.17, the lockfile check and locked development sync passed. The new regression test reproduced the original `OverflowError` on `10**400`. After restricting the finiteness check to floats, pytest 9.2.0 passed all 21 tests. Ruff 0.17.6 passed both repository lint and format checks. uv built a wheel from the source distribution. In a fresh environment outside the checkout containing only the installed project, isolated Python imported the domain from site-packages and verified that `10**400` remained available as an integer with its exact value. The tested wheel has SHA-256 `2692f9d51fdde22fbb028e96fd79f30e760caaa7caa3889ea5ff8b167922cb50`.

[Approved implementation plan](docs/IMPLEMENTATION_PLAN.md#m01--installable-package-and-domain-records) · [Architecture](docs/ARCHITECTURE.md#components-and-dependencies) · [Data contracts](docs/DATA_FORMATS.md#metrics-findings-and-eligibility)

## M02 · Registry input and inspection

**Complete, committed and pushed** at `5e773e5`. The [reader](src/astronomical_frame_selection/storage/registry.py) loads the [version-1 registry](docs/DATA_FORMATS.md#implemented-version-1), preserves recording hierarchy and missing metadata, and resolves paths and selectors. Inspection compares actual entries against role-specific expectations, checks file presence and retains every conflicting source. Structurally invalid input produces diagnostics. An incomplete recording can be inspected alongside a complete one.

**Verification, 11 December 2026.** All 89 tests passed on Windows with CPython 3.12.0, including 68 [registry cases](tests/test_registry.py), with zero skips. Regression tests reproduced all three M02 review findings before correction. Inspection now retains conflicting entries for identical paths, relative aliases and hard links. The four recording frame counts accept nonnegative integers and null. Exact decimal percentage checks preserve values immediately below 100 as separate variants and reject values above 100. Locked sync, lockfile consistency, Ruff lint and repository formatting passed. A fresh core installation of the wheel built from the source distribution read the documented JSON example outside the checkout. It reported five absent pilot variants and the missing reference file at its registered path. Tested wheel SHA-256 `8d3022ced17229f4d58713a856688e063edead2ddd90008fece67bda30e68b07`. Inputs were synthetic. TIFF profile, pixel and ROI checks belong to M03.

## M03 · TIFF decoding and ROI checks

**Complete, committed and pushed.** The [TIFF reader](src/astronomical_frame_selection/storage/tiff.py) inspects headers and decodes exact read-only RGB16 pixels on demand. [Recording inspection](src/astronomical_frame_selection/storage/inspection.py) checks dimensions and saved rectangle bounds, retains stack-specific findings, and verifies that the recorded manual review matches the ROI and reviewed TIFFs. The [data contract](docs/DATA_FORMATS.md#tiff-and-roi) describes the scope digest and recording fields.

**Verification, 11 December 2026.** All 145 tests passed on Windows with CPython 3.12.0, including 56 [M03 cases](tests/test_tiff_roi.py), with zero skips. Eleven regression cases reproduced the three review findings before correction. The updated suite checks metadata overlap in classic TIFF and BigTIFF, linked metadata directories, valid pixels preceding a directory, multiple logical images in one directory and dangling next-directory pointers. An incomplete recording requires an available named ROI basis before a review digest can be issued. Re-anchoring to an available alternate stack permits renewed review. The suite also covers exact non-square RGB16 samples, separate and contiguous channels, strips and tiles, byte order, geometry, rectangle membership and invalidation after file or ROI changes.

Locked sync, lockfile consistency, Ruff lint and formatting passed. A fresh core installation with NumPy 2.5.5 and tifffile 2026.11.26 imported the wheel outside the checkout, decoded all samples of a 5 × 2 RGB16 fixture exactly, and rejected the same file after its pixel offset was redirected into its header. Tested wheel SHA-256 `c4ab9967f720c5169b633dfdb49674a9f2d1277673cc85487409dec0e9e71f6c`. Representative observational exports, scientific ROI suitability and the cost of hashing await pilot evidence.

M03 was committed and pushed at `2a948e0`.

## M04 · Metric execution for an individual stack

**Complete, committed and pushed** at `cb5f9e2`. The [metric executor](src/astronomical_frame_selection/analysis/metrics.py) resolves implementation IDs and effective parameters and produces whole-stack or per-region measurements. The [contract](docs/DATA_FORMATS.md#measuring-an-individual-stack-m04) specifies sample conversion, units, region identity and local failure handling.

**Verification, 11 December 2026.** On Windows with CPython 3.12.0, all 163 tests passed with zero skips, including 18 [M04 cases](tests/test_metrics.py). Three regressions reproduced the execution-boundary defect before correction. Hand-assembled selections containing an invalid later parameter, duplicate ID or no entries now produce zero metric calls. On both a synthetic array and a decoded TIFF, the callback checked all 18 RGB channel values in a three-column, two-row interior rectangle against hand-written expectations. Numerical tests confirmed the endpoint difference −65,535 and squared difference 4,294,836,225. Locked sync, lockfile consistency, Ruff lint and formatting passed. All 18 M04 cases passed independently outside the checkout against the wheel built from the source distribution. Tested wheel SHA-256 `55ea3ac630f4f50de3c1cc5cd3c2079bf2943b64c0ad44f85c423cce154aacfa`.

## M05 · Recording and batch workflow

**Verified and approved by the author.** The [shared workflow](src/astronomical_frame_selection/workflow.py) processes a recording, a selected batch or the whole registry. The [in-memory contract](docs/DATA_FORMATS.md#recording-and-batch-results-m05) covers resolved settings, same-recording differences, eligibility, and partial results on cancellation.

**Verification after focused review, 12 December 2026.** Twelve failing regression cases reproduced all five findings before correction. The [28 workflow cases](tests/test_workflow.py) now cover the original acceptance criteria and the corrections below.

| Finding | Verified outcome |
|---|---|
| Pareto configuration accepted unrelated metrics | Swapped criteria, duplicate IDs, local contrast and a background region in the noise role fail before inspection. A correctly configured but unavailable noise criterion excludes only the front. |
| Mixed numeric operands lost precision | A tested integer one above the binary64 reference at 2⁵³ yields +1 ADU. Reversing the operands yields −1 ADU. Cases cover large exact integers, once-rounded fractional differences and overflow with both absolute values preserved. |
| Independent comparison accepted a foreign row | Foreign tested and reference rows from another session are rejected even with identical local recording, stack and ROI IDs. Valid batch differences remain −399 and +400 ADU in either reference order. |
| Inspection continued opening TIFFs after cancellation | A request during the second recording’s first header inspection stops before its second file opens. Progress identifies that file and the previous recording retains its completed comparisons. |
| Auxiliary measurements could use a substituted TIFF | With absent or malformed ROI, a same-size replacement before decode yields a local `source_changed` finding. The unaffected stack retains its whole-stack value. |

All 191 tests passed with zero skips on Windows with CPython 3.12.0 and pytest 9.2.0. All 191 also passed in a fresh environment outside the checkout against the wheel built from the source distribution. Isolated Python confirmed the workflow imported from that environment’s site-packages. Dependencies came from a locked uv export. The uv 0.12.17 lockfile check and locked development sync, Ruff 0.17.6 lint and repository formatting passed. Tested wheel SHA-256 `30f731acb3220fa0b25bce3d02b2b09976aa50862a29026edf50ab8c8cef1667`.

Verification used synthetic TIFFs and test metrics. Representative observations, hashing overhead and scientific metric selection await pilot evidence.

## M06 · Descriptive and Pareto summaries

**Verified and approved by the author.** The [summary functions](src/astronomical_frame_selection/analysis/summaries.py) compute recording fronts, session medians of paired changes and session recurrence. The [in-memory contract](docs/DATA_FORMATS.md#descriptive-and-pareto-summaries-m06) describes contributions, exclusions, dataset roles, object-level session evidence and cancellation.

**Verification, 12 December 2026.** All 207 tests passed with zero skips on Windows with CPython 3.12.0 and pytest 9.2.0. All 207 also passed in a fresh environment outside the checkout against the wheel built from the source distribution, using dependencies exported from the lockfile. Isolated Python confirmed that the summary module imported from the fresh environment’s site-packages. Locked sync, lockfile consistency, Ruff lint and repository formatting passed. Tested wheel SHA-256 `4e1f841e9918e59db7f48412450e58d9ede4d8eab467aa02ae508126863ae626`.

The [scientific cases](tests/test_summaries.py) and [workflow cases](tests/test_workflow.py) cover unequal sessions, separate pilot data, auxiliary exclusions, multi-ROI omissions, exact ties, adjacent floating-point values, missing criteria and zero denominators. In the hand-worked case, the median paired change was +1 ADU for a three-recording session and +10 ADU for a four-recording session. Both sessions retain their own contributions. Review reproduced and corrected three ways inconsistent inputs could enter the standalone front calculation and a recurrence numerator that could count retained membership from an excluded recording.

The evidence is synthetic. Dispersion, near-zero handling, cross-session agreement, scientific metric selection and multi-ROI aggregation remain open for the pilot.

## M07 · Saved runs, diagnostics and exports

**Verified and approved by the author** on 12 December 2026 in the working tree based on `f4c5d6a`. The [saved-run API](src/astronomical_frame_selection/runs.py) persists the shared workflow's resolved inputs, provenance, outcomes and diagnostics. [Format 1](docs/DATA_FORMATS.md#saved-run-format-1-m07) includes six long-form CSVs, paired PNG and vector PDF figures, a log and a final JSON manifest. Historical reads use saved evidence independently of current inputs.

On Windows with CPython 3.12.0, pytest 9.2.0 and Matplotlib 3.11.2, all 215 tests passed in the checkout and all 215 passed with isolated Python in a fresh environment using the wheel built from the source distribution and locked dependencies. The installed module resolved to site-packages. Wheel SHA-256 `fccf526ce31225060176ed804c89b0ac2127d6b2b682983c7b2558db4f0dfc6c`. Locked sync, lockfile consistency, Ruff lint and formatting passed.

The [initial eight M07 cases](tests/test_runs.py) use synthetic TIFFs and test metrics. They check historical reopening after registry and image changes, exact fractions, unavailable outcomes, zero denominators, interrupted analysis and export, failed publication, previous-run preservation and fatal diagnostics. An injected writer failure exposed loss of the log during exception cleanup. The corrected path retained the traceback and the completed measurements CSV. Representative Pareto and session PNGs were inspected. Pilot validation and resource measurements remain pending.

### M07 corrective verification · 12 December 2026

The [regression suite](tests/test_runs.py) reproduced all four review findings in 11 failing cases before correction. A further case checks a failure on the final log message. The 20 M07 cases are part of the full 227-test suite.

| Finding | Verified outcome |
|---|---|
| Suppressed diagnostic writes | Injected start and finish write failures propagated with logging exceptions suppressed. Both manifests recorded failure and omitted the log. A late failure retained all six completed CSVs. |
| Incomplete historical manifests | A skeletal completed record and five damaged snapshots were rejected. A valid empty registry remained readable. All nine earlier synthetic manifests reopened (one complete, five cancelled and three failed). |
| Git provenance | A temporary local clone with a custom output root reported a clean first invocation and detected existing untracked outputs on the second. |
| Plotting limits | PNG and PDF rendering retained separate ordered points for an integer of $10^{400}$ versus 1, opposite signs at $10^{308}$ and adjacent integers at $2^{53}$. A synthetic Pareto PNG with both extreme axes was visually checked. |

On Windows with CPython 3.12.0, pytest 9.2.0 and Matplotlib 3.11.2, **227 tests passed with zero skips** in the checkout and **227 passed with zero skips** outside it using isolated Python and a fresh installation from a wheel built from the source distribution. The installed run module resolved to site-packages. Locked sync and export, lockfile consistency, Ruff lint and formatting passed. Corrected wheel SHA-256 `94b4f01fa07432f61cc0b27df063730c536cba86c3bc706d2513c3344d2f3bbf`. Lockfile SHA-256 `c0753e6d14ae5e63c99bb6e1ee42a09f08cd2fe297ee9ca212ebdd63a5f38872`. These checks concern synthetic inputs and software behavior.

## M08 · Working command-line interface

**Verified and approved by the author** on 12 December 2026 based on `6eb5280`. The [installed CLI](src/astronomical_frame_selection/cli.py) provides [validation and saved analysis](README.md#command-line) with explicit scope, registry-relative inputs, configurable output roots, progress and cooperative cancellation. The [diagnostic means](docs/DATA_FORMATS.md#cli-diagnostics-m08) cover whole stacks and verified detail regions. Pilot metric selection and scientific validation remain open.

The [initial 16 CLI cases](tests/test_cli.py) exercise the installed launcher with generated TIFFs, ambiguous and fully scoped identities, usage errors, operational failures, changed review scope and incomplete recordings. The synthetic batch retained two eligible paired contributions with median change +0.5 ADU. A missing reference and a truncated TIFF generated separate diagnostics. A long Windows output path initially failed during publication. The corrected writer and reader passed the long-path and custom-root checks. Tests delivered SIGINT synchronously during validation, measurement and export, checking exit 130 and the available partial results.

**Verification.** On Windows with CPython 3.12.0 and pytest 9.2.0, all 243 tests passed with zero skips in the checkout and all 243 passed outside the checkout with isolated Python against the installed wheel built from the source distribution. Before adding development dependencies, the locked core installation without PySide6 or pytest ran both commands. Validation created no run directory and analysis returned a complete run with the expected −399 ADU change. The CLI module imported from site-packages. Locked sync, lockfile consistency, dependency exports, Ruff lint and formatting passed. Tested wheel SHA-256 `0913cef0ded12330cf23a30df376300d3373969d76d797e4e809fa726737dbfa`.

### M08 corrective verification · 12 December 2026

Seven new [launcher regressions](tests/test_cli.py) reproduced all three review findings before correction. All 23 CLI cases passed after correction.

| Finding | Verified outcome |
|---|---|
| Redirected Unicode output | With a forced Windows-1252 stream default, both commands emitted UTF-8. The recording ID `Łódź-★` survived redirection and the reported `wyniki-Łódź` directory reopened successfully. |
| Long Windows input paths | Both commands handled deeply nested absolute TIFF paths and a deeply nested registry with relative TIFF names. Checks covered both headers, the stored paths, the input SHA-256, a 501 ADU measurement and a −399 ADU paired detail change for the verified relative inputs. |
| Option-like identifiers | Both commands resolved `moon s -east` despite a duplicate local ID in another session. Literal selection also distinguished IDs named `--all`, `--help` and `--recording` from command options. |

On Windows with CPython 3.12.0 and pytest 9.2.0, **250 tests passed with zero skips** in the checkout and **250 passed with zero skips** against a fresh installation outside the checkout using isolated Python. The corrected wheel was built from the source distribution. Before installing development dependencies, both commands ran without PySide6 or pytest. The installed CLI imported from site-packages, and the synthetic run returned the expected −399 ADU change under a Unicode output root. Locked sync, lockfile consistency, core and development exports, Ruff lint and formatting passed. Corrected wheel SHA-256 `06fc2db53777f1a8054bf270d1b7e6770c65ed629c8131eb1610350898188c4d`. Lockfile SHA-256 `c0753e6d14ae5e63c99bb6e1ee42a09f08cd2fe297ee9ca212ebdd63a5f38872`.

## M09 · Desktop stack review and ROI

**Implemented against `fab3a02` and approved by the author on 13 December 2026.** The optional [desktop interface](README.md#desktop-stack-review) supports registry navigation, linked previews and source-coordinate rectangle editing. The [ROI writer](src/astronomical_frame_selection/storage/roi.py) distinguishes pending selections from confirmed manual review and protects unrelated registry content.

**Verification.** On Windows with CPython 3.12.0, PySide6 6.12.1 and pytest 9.2.0, **262 tests passed with zero skips** in the checkout and **262 passed with zero skips** against the installed wheel outside the checkout. The isolated suite used the copied tests and project pytest configuration. All 12 new tests used synthetic inputs. Four Qt tests exercised preview lifetime, display gain and sample preservation, zoom, pan, drawing, stack changes, confirmation, navigation and save errors. Eight storage cases covered scoped JSON edits, exact decimal tokens, failed publication, missing or changed review evidence, stale registries, invalid bounds, conflicts and restoration of the reference.

uv built the wheel from the source distribution. The core install validated and analyzed synthetic data without Qt or pytest, reproducing the expected −399 ADU diagnostic change. With the GUI extra and no development tools, the installed GUI entry point opened the fixture and rendered a preview offscreen. The Windows launcher was present. A separate hidden native Qt render checked layout. Locked sync, lockfile consistency, dependency exports and Ruff lint and formatting passed. Wheel SHA-256 `02a45dc1e194e78a2d12b5619aca27508c5b808fc80f73c017dbf6307300b735`. Lockfile SHA-256 `84265e96981c5d7c223b9bfde39ecc9f44b65274f8c9675942f843965d04f17d`.

Recording inspection and preview loading are synchronous. Real-data responsiveness, operator assessment of lunar regions and scientific metric validation remain untested. M10 worker integration and results browsing have not begun.

### M09 corrective verification · 13 December 2026

The [desktop review workflow](README.md#desktop-stack-review) now covers all five findings. The original interaction scenarios passed on a synthetic 4 × 2 RGB16 fixture.

| Finding | Checked behavior |
| --- | --- |
| F01 | Switching stacks with the image outside the viewport left verification disabled. Fit brought the regions into view and the operator still had to confirm. |
| F02 | Drawing the first rectangle on the 25% preview saved that basis despite the available 100% stack. Adding a rectangle on another basis requires confirmation. |
| F03 | Zooming between press and release preserved the intended origin (0, 0), width 3 and height 2 in source pixels. |
| F04 | Confirmed clearing removed the selection and verification together. Cancellation and a stale registry left the file unchanged. |
| F05 | Hiding the comparison pane restored the single preview width and released the inactive image. |

On Windows with CPython 3.12.0 and PySide6 6.12.1, **267 tests passed with zero skips** in the checkout and **267 passed with zero skips** outside it using isolated Python and the wheel built from the source distribution. The suite includes eight [Qt tests](tests/test_gui.py) and nine [ROI persistence cases](tests/test_roi_save.py). The core CLI ran without Qt or pytest and reproduced the synthetic −399 ADU diagnostic change. The installed GUI entry point displayed the synthetic fixture offscreen without pytest. Locked sync, lockfile consistency, dependency exports, Ruff lint and formatting passed. Corrected wheel SHA-256 `6d9af7e7ccd4fbdd366faabe7cbbca00d3b7ae0a4eae96746be52ad87064eb09`. The lockfile digest is unchanged.

## M10 · Desktop execution and results

**Implemented on 13 December 2026 against `cd6a1b2`.** [Desktop execution](README.md#desktop-execution-and-results) runs validation or diagnostic analysis on one Qt worker. The [results browser](src/astronomical_frame_selection/gui/results.py) reopens saved CLI or desktop evidence, including partial runs. It shows findings, selection and provenance, filterable tables, and published figures. Users can copy the existing CSV, PNG and PDF exports.

The [nine new Qt cases](tests/test_desktop_runs.py) use synthetic registries and TIFFs. The batch comparison matched settings, recording evidence and all six tables across the installed CLI and desktop after allowing for distinct run IDs. This includes unavailable outcomes, eligibility reasons and summary exclusions. A separate test with test-only criteria exercised nonempty Pareto rows. Reopening the CLI snapshot after replacing the registry and removing a TIFF preserved the saved results.

During controlled inspection and decode delays, the Qt event loop handled a timer and cancellation while blocking a second job and window closure. Cancellation before the next metric preserved two measurements without batch summaries. Cancellation during CSV publication retained the computed summaries and the finished CSV. Tests also covered stale input, unsaved edits, failed output, invalid snapshots, missing plots, existing export destinations and interrupted copies.

**Verification.** On Windows with CPython 3.12.0 and PySide6 6.12.1, **276 tests passed with zero skips** in the checkout and **276 passed with zero skips** outside it using isolated Python and a fresh wheel built from the source distribution. Before installing development tools, the CLI ran without Qt. The installed GUI entry point then opened the CLI snapshot and reproduced the synthetic −399 ADU comparison in the Qt event loop. A hidden Windows render checked the table layout. Locked sync, lockfile consistency, dependency exports, Ruff lint and formatting passed. Wheel SHA-256 `b6796072c0fcbaf7ab9be758073f98248d49f02432cbabd289e981d2975988d6`. Lockfile SHA-256 `84265e96981c5d7c223b9bfde39ecc9f44b65274f8c9675942f843965d04f17d`.

The release milestone remains pending. These results establish software behavior with diagnostic means and fixtures. Scientific metrics, pilot observations, real-data responsiveness and cancellation latency still require separate evidence.

### M10 corrective verification · 13 December 2026

| Finding | Regression evidence |
| --- | --- |
| F01 | The browser refused to fill missing CSV, PNG and PDF slots in another run. After deliberately replacing those files in a synthetic fixture, the snapshot remained readable and checksum mismatches prevented preview or copy. A legacy CSV from another run failed its ID check. Legacy figures carry a warning. |
| F02 | Changing the recording, registry, ROI, scope or output folder cleared previous completion details. The earlier verified snapshot reopened independently after an ROI edit was saved as pending. |
| F03 | All-recording validation reported zero recordings on an empty registry. CLI and desktop analysis completed with matching settings and six empty tables. Current-recording actions remained disabled. |

Seven new [desktop regression cases](tests/test_desktop_runs.py) bring the M10 desktop suite to 16. The [publication tests](tests/test_runs.py) also check the export digests of complete and failed runs. The export cancellation test checks that only the published CSV has a digest.

On Windows with CPython 3.12.0 and PySide6 6.12.1, **283 tests passed with zero skips** in the checkout and **283 passed with zero skips** in a fresh installation outside the checkout using isolated Python. uv built the corrected wheel from the source distribution. Before installing development tools, the core CLI ran without Qt and the export hashes matched the files. The installed GUI entry point displayed the CLI figure offscreen and reproduced the synthetic −399 ADU comparison. Locked sync, lockfile consistency, dependency exports and both Ruff checks passed. Corrected wheel SHA-256 `06f78c88d1899933134caff94293946262992d9b81b873d9e4ee432c73961a7d`. The lockfile digest is unchanged.

## M11 · Versioned Windows release

**Verified locally on 13 December 2026.** The [release record](docs/WINDOWS_RELEASE.md) identifies source version 0.1.0 at `0a2c226954228a41ee85f0d561ecddf200893651`, the lockfile, reproducible ZIP digest and two synthetic runs. The [installation guide](docs/WINDOWS_INSTALL.md) documents both locked runtime profiles. The archive and verification outputs remain local.

Separate fresh Windows installations outside the checkout exercised the Qt-free CLI, the native GUI launcher and historical CLI-run browsing from a different working directory. Both interfaces reproduced the expected synthetic −399 ADU diagnostic difference and equivalent tables. A third extraction passed all 283 tests with zero skips and both Ruff checks. The ZIP has no Git metadata, so its release manifest supplies the source revision. Standalone delivery remains conditional under O13. Scientific metric approval and observational performance measurements remain pending.

### Release review

13 December 2026 · Rebuilding the source ZIP reproduced SHA-256 `491508849d2348c25c288a54c0f333fb8513aa71770ffef5e3b4fe4db41b749e`. The archive passed CRC, membership, manifest digest and source blob checks. Both retained snapshots matched the synthetic registry and TIFFs. Independent red-channel means reproduced the whole-image and detail changes. All 20 export checksums matched, and the six corresponding tables agreed after accounting for run IDs.

**M11-F01 · Medium · resolved.** The original [builder](scripts/build_windows_release.py) opened the final ZIP directly in exclusive creation mode. In a separate temporary directory, raising `OSError` on the fourth member write left a readable three-member ZIP at the final path. Its CRC check passed for those members. Retrying raised `FileExistsError`. The verified archive above is complete.

### M11 corrective verification

13 December 2026 · The builder now closes and rereads a temporary ZIP under the destination directory. It verifies the complete ordered member list and every member’s bytes against the intended payload, including the manifest. Windows publishes the verified file by a single rename that refuses an existing destination.

Four of the five [release tool tests](scripts/test_windows_release.py) failed before correction. All five now pass. An interrupted write, missing member or altered member leaves no final ZIP or staging directory and permits immediate retry. A pre-existing archive and a destination created during the build both survive unchanged.

**288 passed in the checkout, 283 passed in a fresh extraction, zero skipped in either suite.** The five builder tests run only in the repository. Locked sync, lock consistency, dependency exports, package checks and both Ruff checks passed. Two corrected builds matched the original verified ZIP byte for byte. The application revision, guide, lock and archive digest are unchanged.

The [corrective release record](docs/WINDOWS_RELEASE.md#corrective-verification) identifies the new CLI and desktop runs. Separate clean installations reproduced the synthetic −399 ADU changes and matching tables. All 20 export digests matched.
