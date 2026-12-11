# 5.2 Data contracts and reproducibility

A manually maintained, versioned JSON registry will organize experiment data by object, observing session, recording and actual stack. It identifies the pilot or main-study role and links each recording to its source video, acquisition and processing metadata, and saved regions. It stores the expected percentages by dataset role separately from the observed stack entries. This lets validation detect an expected variant with no entry and report conflicting entries at the same percentage. A stack record identifies its nominal percentage and its actual retained count when available. Relative dataset paths are resolved from the registry directory so that opening the same registry from a different working directory preserves the input references.

The TIFF contract preserves one uncompressed image with three unsigned 16-bit red, green and blue samples per pixel. The loader is designed to return exact sample values as an array indexed by row, column and channel. The 448 × 448 Saturn file described in §3.2 is one example of that profile. The design accepts other valid dimensions. Header checks, pixel decoding and compatibility across variants are separate steps. Pilot ROIs use integer rectangles in source-pixel coordinates. For a rectangle with origin `(x, y)`, width `w` and height `h`, the included columns satisfy `x ≤ column < x + w` and the rows satisfy `y ≤ row < y + h`. The entire rectangle must fit the applicable source image. The record identifies the basis stack and the dimensions used to place the region. Manual verification refers to those saved regions and the specific stack set reviewed. Changing either requires renewed verification for the affected comparison.

Each metric outcome carries the recording and stack identities, the retained percentage, metric identity, unit and applicable region identity. It contains a finite value or an unavailable status with a reason. A valid zero is stored numerically. A non-finite result is recorded as unavailable and can be traced to its finding. Eligibility is a separate decision for each analysis purpose. For example, a valid absolute sharpness value can be preserved from a recording with a missing 100% stack, even though that recording cannot enter the main paired comparison or contribute a complete Pareto front. The run record will distinguish unattempted work from failed measurements.

<a id="fig-data"></a>

~~~mermaid
flowchart LR
    registry["Registry: object, session, recording, stack"] --> checked["Verified run inputs"]
    tiff["TIFF samples and input hashes"] --> checked
    regions["Saved regions and verification"] --> checked
    checked --> outcomes["Metric values and unavailability"]
    outcomes --> eligibility["Paired comparisons and eligibility"]
    eligibility --> exports["Run record, tables, figures and log"]
    checked -->|Input snapshot and provenance| exports
~~~

*Figure fig-data. Planned lineage from experiment inputs to saved analysis artifacts. Original diagram based on the approved architecture and data contracts at repository revision `4e0fa33`. The labels describe the intended data relationships.*

Each analysis invocation is designed to snapshot its effective inputs and configuration before measurement. The unique run directory will store `run.json`, long-form CSV tables, PNG previews, vector PDF figures and the diagnostic log `run.log`. The run record will link outputs to the registry and measured TIFF hashes, saved ROI verification, resolved metric implementations and parameters, and the software environment. Source revision, working-tree state and lockfile digest will be recorded when available. A stochastic pilot procedure will also record its generator, seed and parameters. Input hashes allow a rerun to check file identity. The original inputs must be retained separately. The planned main-study runs will use an identifiable clean revision or an archived build associated with that revision.

Artifacts will be published after each file has been written completely, with the final run status recorded last. A cancelled run can retain finished measurements and completed eligible comparisons. Batch summaries require processing of the full selected scope. Previously saved results will be reopenable with their own run context after registry changes. Exact schema fields, identifier syntax, reason-code spellings and most export filenames are implementation decisions. The pilot still governs metric formulas, intensity representation and region aggregation.
