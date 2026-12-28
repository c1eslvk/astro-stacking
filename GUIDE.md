# User guide

[Overview](README.md) / [Windows installation](INSTALL.md) / [Measurement reference](METRICS.md)

| Task | Where to start |
| --- | --- |
| Explore one recording | [Quick Compare](#quick-compare) and [alignment checks](#check-alignment-and-extend-exploratory-previews) |
| Prepare a study | [New project](#create-a-project-on-the-desktop), [manual JSON](#prepare-your-own-files) or [processing logs](#review-processing-logs-and-save-project-revisions) |
| Check the inputs | [File integrity](#input-integrity), [region placement](#guide-roi-placement) and [stack review](#desktop-stack-review) |
| Run an analysis | [Desktop](#desktop-execution-and-results) or [command line](#command-line) |
| Revisit results | [Saved runs](#inspect-results-and-historical-evidence), [reports](#export-saved-evidence-to-xlsx-svg-and-pdf) and [repeatability](#repeatability-h3) |

Desktop 0.3.0 opens on **Start**. Press **F1** to open the offline guide. It follows the active workspace and Quick Compare step. Leave it open as you work or select **How to read the measurements** for a glossary.

A region of interest (ROI) is a rectangle you select on a stack. Check that the same rectangle covers the same feature in every variant.

## Quick Compare

1. **Images**. Check the object. Add individual files from different locations, drag TIFFs onto the workspace or use **Add folder…**. Select the recording when multiple folders are found. Check that the selected directory contains variants of one recording. Identical names are distinguished by folder. **Confirm suggested %** fills only empty cells. A filename conflicting with its AS_P folder gives no suggestion. Leave unknown values blank.
2. **Select regions**. Click a detail and then a smooth illuminated area on the object. Use disjoint regions. Standard detail sizes are 14 × 16 px on Jupiter, 10 × 12 on Saturn and 32 × 32 on the Moon. Noise uses 8 × 8 on planets and 16 × 16 on the Moon. Drag a box, use the arrows with an image focused or adjust X and Y in **Advanced**. **Fit object** estimates a bright bounding box for display only. Review every variant with the selectors or **Next variant** and confirm the visual checks.
3. **Compare** opens Results. Use the chart selector for sharpness, estimated noise, contrast or the trade-off. Hover for values, click a bar or point to compare images, or use **Expand chart**. Green denotes Pareto membership and a star denotes a recommendation. Unlabeled images use their row number. Check **Detailed metrics** for flags and changes from 100% when all labels and the reference are present. The recommendation summary uses the sharpest variant as its baseline. Lunar selection remains disabled.
4. **Save as project…** stores an exploratory JSON with links, hashes and region geometry. Adding images retains the regions and confirmed labels. Editing inputs, changing regions or reopening a project requires fresh review. **Export…** writes full-precision `results.json` and four SVGs in a new directory. No research registry is modified.

## Check alignment and extend exploratory previews

Quick Compare accepts matching uncompressed RGB8 files for display only. RGB16 remains mandatory for scores. An exploratory guard checks a 32 px neighborhood near detail against the first file over ±4 px. Ambiguous or shifted peaks, correlation below 0.7 or a mean ratio outside 0.8–1.25 suppress selection. These conservative heuristics require visual confirmation. Automatic registration was deferred because a local translation cannot establish common scale or geometry. No resampling enters measurements. Import, measurement and report generation use background work.

## Guide ROI placement

Select a placed region and use **Suggest position on left image** in Quick Compare. Inspect the preview and choose **Apply** or **Cancel**. In Stack review, choose the left basis, select a region and use **Suggest selected ROI…**. Within ±4 pixels of the centered standard footprint, the helper checks a two-pixel margin, illumination and variation across nine tiles. It rejects completely flat regions. Failure reports the most common reasons among the 81 positions. Placement remains manual when no suggestion fits. Check for rings, limbs, shadows and inappropriate terrain on every variant.

## Create a project on the desktop

1. In **Stack review**, select **New project…** and choose a new JSON filename in a writable study folder. Confirm the expected retention percentages. The form accepts distinct whole percentages including 100 and starts both roles with the same list. Existing projects can have separate lists per role.
2. Select **Add session…**, choose or type an object ID and give the session an ID. Use **Add recording…** to select the session, enter a recording ID and choose main or pilot. Date, equipment, optics, camera settings and counts are optional. Open **Recording details…** to inspect source information and reasons for unknown values.
3. Select the recording and choose **Import TIFFs…** → **Select TIFF files…** or **Add folder…**. Use unsharpened, uncompressed RGB16 TIFF stacks from that recording with the same geometry, alignment, scale and processing. Check each proposed mapping against your stacking settings. A filename suffix or an AS_P folder can suggest a percentage. Check all mappings before saving. Select the correct file for each row and enter actual contributor counts only when known. Hover over the filename or digest for the full path or SHA-256.
4. Select **Save** to link the mapped files. Resolve conflicts and review any warnings about reused files, identical copies or missing percentages. Only mapped files are registered. Import uses relative links for files inside the project folder and absolute links otherwise. Keep linked files in place. Adding a missing variant preserves existing rectangles and requires a fresh review.
5. Follow [Desktop stack review](#desktop-stack-review), then [Desktop execution and results](#desktop-execution-and-results). For Jupiter and Saturn see [Planetary analysis](METRICS.md#planetary-analysis). Lunar projects support intake, review, diagnostics and the dedicated [Lunar profile](METRICS.md#lunar-analysis). The planetary metrics exclude the Moon.

The project controls append sessions, recordings and missing variants. They do not overwrite existing assignments. The registry also supports the manual format below for CLI use.

## Review processing logs and save project revisions

Select a recording and choose Edit copy / import logs. Preview single-source PIPP 2.5.9 summaries, AutoStakkert 4 session files or single-file processing logs. Verify source names before applying. Conflicts preserve existing values. Log history stores paths, hashes and recognized fields. Configured percentages never set contributor counts. Edit project notes and JSON metadata, or replace links in a new sibling registry. Replacements invalidate ROI and old stack metadata. Review and validate the revision before analysis.

## Prepare your own files

1. Create a writable study folder outside the checkout. Save one uncompressed unsigned 16-bit RGB TIFF per setting. Use the same dimensions, alignment, image scale and processing for each recording.
2. Save the example below as `experiment.json` in that folder. Replace the sample paths and identifiers with your own. The example uses two settings for a minimal comparison. Add one stack per setting and list the expected percentages once for each dataset role. Include 100 as the reference.
3. Choose **Open registry…** in the application and open the JSON file. A missing ROI review is expected until you verify the regions. The application updates the JSON when you save a review. Keep a backup of your registry.

```json
{
  "format_version": 1,
  "study_settings": {"expected_percentages": {"main": [25, 100]}},
  "objects": [
    {
      "object_id": "jupiter",
      "sessions": [
        {
          "session_id": "night-01",
          "recordings": [
            {
              "recording_id": "capture-01",
              "dataset_role": "main",
              "stacks": [
                {"stack_id": "p25", "retained_percent": 25, "path": "images/p25.tif"},
                {"stack_id": "reference", "retained_percent": 100, "path": "images/p100.tif"}
              ]
            }
          ]
        }
      ]
    }
  ]
}
```

Relative image paths start at the JSON file's directory. Keep original TIFFs read-only. Use distinct recording IDs and avoid reusing one image under different IDs.

## Input integrity

Use **All recordings** or `afs validate --registry experiment.json --all` to check for reuse across the entire registry. A single-recording run checks only that recording. Validation reads the bytes of supported TIFFs for SHA-256 without decoding the image arrays.

- To check against an original checksum, add `metadata.tiff_sha256` to the stack entry, for example `"metadata": {"tiff_sha256": "..."}`. Replace the placeholder with the 64 hexadecimal digits from a trusted copy. In PowerShell, use `(Get-FileHash -Algorithm SHA256 .\images\p25.tif).Hash`. An omitted or null value means no declared checksum.
- A malformed or mismatched checksum excludes that stack. Check the original file and mapping before correcting the registry. A changed set may require renewed ROI review. The program never updates a declared checksum automatically.
- One physical file assigned to different percentages in the same recording remains a conflict. Reuse across recordings and byte-identical copies at distinct paths produce review warnings identifying both entries. Warnings appear on later occurrences and do not automatically exclude measurements. Different TIFF encodings of the same pixels may have different file hashes.

## Desktop stack review

1. Select a recording or stack in the experiment tree. Check the findings and ROI basis. The initial basis for a new selection defaults to a supported 100% stack when available. Choose an available alternative for an incomplete set.
2. Enable **Compare** and choose the stacks above the previews. Both panes share zoom, center and display gain. Use the wheel to zoom, right drag to pan and **Fit** to recenter.
3. Click on the object for a standard detail rectangle. After the first detail, click a separate smooth area for noise. Check the tool below the image before clicking again. Left drag adds a custom detail rectangle. The first rectangle sets the basis to the stack you drew on. If you draw on another stack later, confirm the change of basis for the whole selection or cancel the new rectangle. Select a row to change its purpose or integer coordinates. Cyan marks detail, amber marks on-object noise and magenta marks background noise.
4. **Save pending** writes the selection and clears its prior verification. To delete a saved selection, remove every region, choose **Clear saved ROI** and confirm. Cancelling leaves the file unchanged.
5. To verify, bring all current rectangles into view together on each supported stack. Use **Fit** if the displayed count stops advancing. Check object position, scale and coverage, then confirm **Verify and save**. Editing the selection or changing its basis restarts the display count.

All three save actions update the registry in place. Keep other editors closed while saving. TIFFs remain read-only.

## Desktop execution and results

1. In **Stack review**, select the recording and save or discard any ROI edits. Reopen the registry if it has changed on disk.
2. In **Validate and analyze**, choose the current recording, its session and role, its object and role across sessions, or all recordings. Session and object selections stay within the current object. Results remain separated by session. For a valid empty registry, only **All recordings** is available for execution. **Validate** inspects the registry, TIFF headers, SHA-256, duplicate inputs, geometry and stored reviews. It leaves the output folder untouched.
3. Choose an output folder (default `results/` under the working directory) and select **Analyze and save**. Check the selected profile before starting. The GUI and CLI share one analysis engine.
4. The progress bar refers to the current stage. **Cancel** requests a stop at a checkpoint. Wait for the final status before closing. A cancelled analysis can contain measurements and only some of the exports. **View saved run** opens the finished or cancelled analysis.

### Reopen a run

To reopen a historical CLI or desktop run, use **Saved runs** even without a registry. Choose **Browse output folder** and select a run ID, or open its `run.json`. Check the status, findings and saved inputs. Select a table and filter by ID, metric or reason. Pareto rows appear only when the saved run includes front membership.

### Browse figures

**Figures** shows saved PNG pages. Use **Fit** or **1:1** and drag to pan. Select a published CSV, PNG or PDF below the tabs and copy it to a separate folder. The browser refuses to write into a run directory or overwrite a file.

Changing the registry, recording, ROI, scope, profile or output folder resets the execution status and **View saved run** shortcut. Existing runs remain available under **Saved runs**.

The browser checks new exports against the SHA-256 values in their snapshot before preview or copy. Missing or mismatched files leave the saved tables accessible. Older snapshots have no checksums. The browser checks their CSV headers, row counts and run IDs and flags their figures as unverified.

## Inspect results and historical evidence

**Saved runs** → **Tables and exclusions** offers object, session, recording and role filters where the table has those fields. Text search applies within the selection. Session rows report the median, minimum, maximum, positive, negative and exact zero counts of available paired changes. The count is the number of contributing recordings. Blank statistics indicate no values. Front recurrence uses the numerator and eligible count. Object rows keep the session IDs. CSV exports retain the same statistics.

**Saved runs** → **Import verified results…** opens a historical D74 publication in place. Select its `manifest.json`. Keep the original layout with the publication two directories below the project root and the companion `D74-evidence.zip` at the relative path recorded in the manifest. This optional viewer checks the supplied manifest against the ZIP, every archived member and the published CSV, PNG and PDF copies. Use a trusted manifest. The checks establish file consistency, not authorship.

View **Scores** and **Summary**, preview the figure or inspect the original run ID and provenance. The viewer distinguishes external study-script results from native application runs. It reads no source TIFFs, extracts no archive files and creates no replacement run. **Copy export to folder…** checks the selected published file again before copying it to a new destination.

## Export saved evidence to XLSX, SVG and PDF

Use XLSX / SVG / PDF in Saved runs for native snapshots or in Repeatability after review for a separate H3 bundle. Choose an external folder. The report uses saved scores, all A24 strategies with the default Balanced preference, and available hash-checked input pairs for illustration. Missing images do not prevent export. Use `snapshot.json` for full precision and provenance. The original D74 publication stays on its read-only path.

## Command line

From the checkout, replace the example path with your study folder.

```powershell
$registry = 'D:\MyStudy\experiment.json'
.\.venv\Scripts\afs.exe validate --registry $registry --all
.\.venv\Scripts\afs.exe analyze --profile planetary --registry $registry --recording jupiter night-01 capture-01 --output-root results
```

Choose `--all` or `--recording` with either one unique local ID or three IDs in object, session, recording order. Relative TIFF paths start at the registry directory. Relative output roots start at the working directory and default to `results/`.

Read redirected stdout and stderr as UTF-8. On Windows, supply ordinary paths for long registry, TIFF and output locations. The application adds extended-length prefixes internally for file access.

`validate` reports registry findings, file presence, TIFF headers, geometry and saved region verification without creating a run. Pixel decoding happens during `analyze`, which repeats inspection and saves a run.json snapshot and exports. Analysis writes the absolute directory path to stdout and sends progress, findings and termination details to stderr.

| Exit | Meaning |
|---|---|
| 0 | Completed, possibly with local findings or exclusions |
| 1 | Operational failure or a numerical verification failure |
| 2 | Invalid arguments or an unknown or ambiguous recording |
| 130 | Ctrl+C stopped the operation at a checkpoint. Analysis prints the saved partial directory when publication succeeds. |

## Repeatability (H3)

1. In **Repeatability → Add sources…**, select completed Planetary, Lunar or Contrast `run.json` files or a verified D74 publication `manifest.json`. Add further folders separately. The application reads saved evidence without opening TIFFs. Inspect the selected row for source metadata, flags and method errors.
2. Before looking at results, freeze the percentages including 100 and group comparable recordings. Enter the observing date (YYYY-MM-DD) and one event ID per observing night for each target, even across midnight. Use separate strata for incompatible acquisition, processing, scale, ROI classes or lunar illumination. Check Jupiter belt transitions, Saturn disk shading and matching lunar formations manually. Exclude pilots and technical material. Review registration and placement flags.
3. Set **Review** to `include` or `exclude`. Explain exclusions, lunar eligibility, D74 compatibility and resolved warnings in **Note**. Use **Missing event…** with date, ID, stratum and reason for a planned night without usable sources. An excluded row alone does not reserve a night. Save the plan under a new filename outside the source folders. Keep private plans local as they contain paths and metadata.
4. Choose **Review results**. Inspect Coverage and Exclusions before Summary, Sessions, Pairs and Influence. Exclusions lists issues across all groups. Use **All scopes** for supplementary single-metric results. The chart shows recording changes, session medians and signs. Changing either neutral band previews sensitivity from cached evidence. Both default to zero.
5. **Export report…** rechecks the sources and writes a new folder. Keep the plan (`h3.json`), primary CSV tables, PNG/PDF figures, `sensitivity.json` and checksums with runtime details in `report.json`. Reopen a plan with **Open plan…**. Changed included files require renewed review.

### Repeatability in PowerShell

```powershell
$afs = '.\.venv\Scripts\afs.exe'
& $afs repeatability --draft .\night1\run.json .\night2\run.json --output-root .\reports
# Review reports\h3-draft.json in the desktop app and save as reports\reviewed.json.
& $afs repeatability --manifest .\reports\reviewed.json --output-root .\reports
```

For manual JSON editing, retain source identity and hashes. Edit `event`, `date`, `stratum`, `review` and `note` per row. Set `percentages`, `sharpness_band` and `noise_band` at plan level. Relative source paths resolve from the plan directory. A missing row has target, event, date, stratum, review set to missing and note, with no source.

### Interpret agreement across nights

For each target, stratum and setting below 100%, subtract the same recording's 100% score before taking session medians. Joint S and N use the same complete recordings across the exact planned grid. Each event has equal weight. An unordered pair agrees when both corresponding signs match and are nonzero. Any opposite signs conflict. Remaining pairs are indeterminate and stay in the denominator. One event has no rate, two give preliminary evidence. Aim for at least three comparable events with three or four recordings each. Check partial coverage and mixed signs even when all observed pairs agree.

Primary signs use exact zero. Sensitivity treats absolute changes up to the selected bands as neutral (S in code²/px², N in code). Influence omits each recording in turn. Contrast changes in percentage points and planetary Pareto counts are supplementary. Only Pareto counts include 100%. The report is descriptive and does not decide the hypothesis.
