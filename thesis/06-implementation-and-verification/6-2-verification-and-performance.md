# 6.2 Verification and performance

**Verification baseline, 11 December 2026.** In the existing local environment, Python 3.12.0 and pytest 9.2.0 were available. A collection-only check at revision `4e0fa33` returned zero collected tests (pytest exit code 5). There were no application test files or saved verification reports in the inspected checkout. Application test outcomes, pilot validation findings and performance measurements are pending. The Saturn TIFF inspection documented in §3.2 established an input profile. Testing the loader against that profile depends on a working implementation.

The testing strategy distinguishes software verification, scientific pilot validation and performance measurement. Verification will use independently calculated expected values for numerical results and controlled real-file fixtures for decoding and workflow behavior. Pilot validation will assess whether the candidate metrics remain interpretable under controlled blur, noise and contrast perturbations and on the recorded targets. Benchmark records will pair elapsed time and peak memory for a single recording and a representative batch with the dataset scope and environment.

| Evidence area | Result pending | Record to cite when available |
|---|---|---|
| Numerical and region tests | Sample precision, region indexing, overflow prevention, reference pairing, session summaries and Pareto membership | Test revision, fixture identity, independently computed expectations, tolerances where applicable, and test results |
| Real-file workflow and error recovery | TIFF decoding, registry-relative paths, missing or conflicting variants, export consistency and interrupted run handling | Fixture registry and TIFFs, invocation, structured findings, completed artifacts and test log |
| Interface and release verification | Equivalent CLI and GUI measurements and eligibility, shared display settings, historical run browsing, and fresh locked Windows installations | Identifiable build, common test inputs, compared outputs, release checks and any deviations |
| Scientific pilot | Candidate response to controlled perturbations and representative real stacks | Pilot identifiers, perturbation settings and seeds where applicable, observed responses and dated author approvals |
| Performance | Runtime, peak memory, TIFF hashing overhead, desktop responsiveness and cancellation latency | Hardware and software environment, stack sizes and counts, resolved settings and associated run or benchmark records |

: Planned verification evidence and reporting fields. {#tbl-verification}

The planned numerical performance targets remain provisional. Report the measured size of any subset benchmark, and distinguish it from a full-dataset benchmark. Record final limits after the pilot measurements and approval. [Testing strategy](../../docs/TESTING_STRATEGY.md) · [Pilot study plan](../../docs/PILOT_STUDY.md)
