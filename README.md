# Astronomical Frame Selection

Compare unsharpened RGB16 TIFF stacks from the same recording at different frame retention settings. Review matching regions side by side, validate a collection and export measurements, tables and plots. Stacking takes place in external software.

**Analysis profiles.** Both interfaces default to diagnostic red-channel means over the whole stack and each verified detail region. Choose [Planetary](#planetary-analysis) for independently checked disk sharpness and residual variation, paired changes, Pareto fronts and [stack recommendations](#stack-recommendations). Choose [Contrast](#local-contrast-h2) for independent H2 measurements on Jupiter, Saturn and the Moon. [Lunar](#lunar-analysis) measures Moon sharpness, short-range fluctuations and contrast together.

Use [Repeatability](#repeatability-h3) to compare saved changes across observing nights without accessing source images.

## Install on Windows

For a Windows source ZIP, follow [INSTALL.md](INSTALL.md) in the extracted folder. The steps below cover a Git checkout.

Use Git, 64-bit Python 3.12 and uv. Run these commands in PowerShell.

```powershell
git clone https://github.com/c1eslvk/astro-stacking.git
Set-Location astro-stacking
uv sync --locked --no-dev --extra gui
.\.venv\Scripts\afs-gui.exe
```

For a command-line installation only, use `uv sync --locked --no-dev`. Keep the source folder with its editable installation. The app requires no private data, external study scripts or research documents.

## Create a project on the desktop

1. In **Stack review**, select **New project…** and choose a new JSON filename in a writable study folder. Confirm the expected retention percentages. The form accepts distinct whole percentages including 100 and starts both roles with the same list. Existing projects can have separate lists per role.
2. Select **Add session…**, choose or type an object ID and give the session an ID. Use **Add recording…** to select the session, enter a recording ID and choose main or pilot. Date, equipment, optics, camera settings and counts are optional. Open **Recording details…** to inspect source information and reasons for unknown values.
3. Select the recording and choose **Import TIFFs…** → **Select TIFF files…**. Use unsharpened, uncompressed RGB16 TIFF stacks from that recording with the same geometry, alignment, scale and processing. Check each proposed mapping against your stacking settings. A numeric filename suffix can suggest a percentage. Select the correct file for each row and enter actual contributor counts only when known. Hover over the filename or digest for the full path or SHA-256.
4. Select **Save** to link the mapped files. Resolve conflicts and review any warnings about reused files, identical copies or missing percentages. Only mapped files are registered. Import uses relative links for files inside the project folder and absolute links otherwise. Keep linked files in place. Adding a missing variant preserves existing rectangles and requires a fresh review.
5. Follow [Desktop stack review](#desktop-stack-review), then [Desktop execution and results](#desktop-execution-and-results). For Jupiter and Saturn see [Planetary analysis](#planetary-analysis). Lunar projects support intake, review, diagnostics and the dedicated [Lunar profile](#lunar-analysis). The planetary metrics exclude the Moon.

The project controls append sessions, recordings and missing variants. They do not overwrite existing assignments. The registry also supports the manual format below for CLI use.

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
3. Left drag adds a detail rectangle. The first rectangle sets the basis to the stack you drew on. If you draw on another stack later, confirm the change of basis for the whole selection or cancel the new rectangle. Select a row to change its purpose or integer coordinates. Cyan marks detail, amber marks on-object noise and magenta marks background noise.
4. **Save pending** writes the selection and clears its prior verification. To delete a saved selection, remove every region, choose **Clear saved ROI** and confirm. Cancelling leaves the file unchanged.
5. To verify, bring all current rectangles into view together on each supported stack. Use **Fit** if the displayed count stops advancing. Check object position, scale and coverage, then confirm **Verify and save**. Editing the selection or changing its basis restarts the display count.

All three save actions update the registry in place. Keep other editors closed while saving. TIFFs remain read-only.

## Desktop execution and results

1. In **Stack review**, select the recording and save or discard any ROI edits. Reopen the registry if it has changed on disk.
2. In **Validate and analyze**, choose the current recording, its session and role, its object and role across sessions, or all recordings. Session and object selections stay within the current object. Results remain separated by session. For a valid empty registry, only **All recordings** is available for execution. **Validate** inspects the registry, TIFF headers, SHA-256, duplicate inputs, geometry and stored reviews. It leaves the output folder untouched.
3. Choose an output folder (default `results/` under the working directory) and select **Analyze and save**. Check the selected profile before starting. The GUI and CLI share one analysis engine.
4. The progress bar refers to the current stage. **Cancel** requests a stop at a checkpoint. Wait for the final status before closing. A cancelled analysis can contain measurements and only some of the exports. **View saved run** opens the finished or cancelled analysis.
5. To reopen a historical CLI or desktop run, use **Saved runs** even without a registry. Choose **Browse output folder** and select a run ID, or open its `run.json`. Check the status, findings and saved inputs. Select a table and filter by ID, metric or reason. Pareto rows appear only when the saved run includes front membership.
6. **Figures** shows saved PNG pages. Use **Fit** or **1:1** and drag to pan. Select a published CSV, PNG or PDF below the tabs and copy it to a separate folder. The browser refuses to write into a run directory or overwrite a file.

Changing the registry, recording, ROI, scope, profile or output folder resets the execution status and **View saved run** shortcut. Existing runs remain available under **Saved runs**.

The browser checks new exports against the SHA-256 values in their snapshot before preview or copy. Missing or mismatched files leave the saved tables accessible. Older snapshots have no checksums. The browser checks their CSV headers, row counts and run IDs and flags their figures as unverified.

## Inspect results and historical evidence

**Saved runs** → **Tables and exclusions** offers object, session, recording and role filters where the table has those fields. Text search applies within the selection. Session rows report the median, minimum, maximum, positive, negative and exact zero counts of available paired changes. The count is the number of contributing recordings. Blank statistics indicate no values. Front recurrence uses the numerator and eligible count. Object rows keep the session IDs. CSV exports retain the same statistics.

**Saved runs** → **Import verified results…** opens a historical D74 publication in place. Select its `manifest.json`. Keep the original layout with the publication two directories below the project root and the companion `D74-evidence.zip` at the relative path recorded in the manifest. This optional viewer checks the supplied manifest against the ZIP, every archived member and the published CSV, PNG and PDF copies. Use a trusted manifest. The checks establish file consistency, not authorship.

View **Scores** and **Summary**, preview the figure or inspect the original run ID and provenance. The viewer distinguishes external study-script results from native application runs. It reads no source TIFFs, extracts no archive files and creates no replacement run. **Copy export to folder…** checks the selected published file again before copying it to a new destination.

## Lunar analysis

Use the **Lunar · sharpness, noise and contrast** profile for object ID `moon`. Pilot and main recordings remain separate. This profile is available for scientific validation. **No lunar rankings or recommendations** are enabled. Keep the original TIFFs read-only. Use one uncompressed RGB16 image per configured percentage before sharpening, with identical registration, sampling, output geometry and intensity coding.

1. In **Add recording**, record the lunar feature and phase / illumination when known. Select **pilot** for a new feasibility series. Record equipment and exposure. Use the same input frame pool and fixed processing settings. For the six-setting design use 5, 10, 25, 50, 75 and 100%.
2. In **Stack review**, choose the 100% image as basis. Select one cyan **Detail** region (32 × 32 px) on textured, illuminated terrain. Leave four pixels on each side for the translation check. Choose one disjoint amber **On object noise** region (16 × 16 px) on a nearby smooth plain with comparable illumination. Avoid sky, shadows, clipping, obvious relief, seams and edge fill. An optional green **Lunar control** region (16 × 16 px) on a second plain must be disjoint from both. Leave a one-pixel margin around the noise patch.
3. Check every variant with **Compare** and matched gain. Verify coverage, registration and valid source pixels before **Verify and save**. If no credible plain exists, omit the noise ROI. Missing, overlapping or incorrectly sized noise regions leave verified detail results available. Changed files or unverified coordinates require a new review.
4. Choose **Validate and analyze** → **Lunar** → **Analyze and save**, or use the command below. Open the saved overview for review flags. See **Measurements**, **Comparisons** and **Figures** for scores and signed changes from 100%. With the run open, **Stack review** shows S, N, primary C and available changes beside matching previews. Review warnings before interpreting the session summaries.

```powershell
.\.venv\Scripts\afs.exe analyze --profile lunar --registry $registry --recording moon night-01 capture-01 --output-root results
```

**Calculations.** Stored intensity uses 0.2126 R + 0.7152 G + 0.0722 B. One decode supplies five measurements. S (`moon.gradient.v1`, code²/px²) averages squared Sobel gradient magnitude on 784 valid centers after one normalized 3 × 3 Gaussian (σ 0.5 px, Sobel divisor 8). N (`moon.residual.v1`, code units) uses residuals from a six-term quadratic fit centered at (7.5, 7.5). For offsets (1,0), (0,1), (1,1), (1,−1), (2,0), (0,2), take half the mean squared residual difference, then the square root of the equally weighted average of six components. Counts are 240, 240, 225, 225, 224 and 224 overlapping pairs. [Contrast](#local-contrast-h2) uses the same detail ROI, with 5 px primary and 3 and 7 px sensitivity windows. Scalar arithmetic independently checks nominal scores, intermediate arrays and signed changes. Missing 100% preserves absolute measurements. Session statistics require complete series separately per metric.

**Review evidence.** In `measurements.csv`, read `value`, `lunar_delta` and `unit` together. Contrast is a ratio. The preview multiplies it by 100. Nominal S, N and primary C include rectangle coordinates, mean intensity, endpoint flags and placement trials. N includes six squared components. Each trial moves one pixel along an axis or uses a centered 8 × 8 noise patch or the optional second plain. `trial_deltas` compares identical perturbations to 100%. `sign_reversals` lists trials with opposite signs to the nominal change. These auxiliary diagnostics are outside the nominal scalar checks.

**Registration.** The S row reports the best integer offset (x, y) in the tested image relative to the reference detail patch using Pearson correlation over ±4 px. A nonzero, tied, undefined or unavailable offset requires inspection. No automatic recentering occurs. Flags prompt manual review and do not by themselves remove numeric rows. Withhold unresolved cases from scientific interpretation. Verify feature correspondence visually even at zero offset. Shading and unresolved relief can affect N. It is not a calibrated detector-noise measurement.

## Local contrast (H2)

1. Select **one detail ROI** on the unsharpened 100% stack and verify the same coordinates on every variant before viewing scores. Use object IDs `jupiter` (14 × 16 px, belt transition), `saturn` (10 × 12 px, disk excluding rings) or `moon` (32 × 32 px, textured illuminated relief). Sizes are width × height. Avoid sky, clipped areas and deep shadows. The lunar size needs observational validation. Record the feature and illumination for comparison across sessions.
2. Select **Contrast · local RMS (H2)** under **Validate and analyze**. Choose the scope and **Analyze and save**. The equivalent CLI command is `afs analyze --registry experiment.json --profile contrast --all --output-root results`. No noise ROI is required. Existing planetary measurements stay separate. This profile does not select winners.
3. In **Saved runs**, open **Measurements** and filter for `primary` (5 px) or `sensitivity` (3 and 7 px). Inspect **Figures** for each recording and session. With the saved contrast run open, return to **Stack review** and enable **Compare**. Matching verified images show primary C in percent and ΔC in percentage points. Editing the ROI hides those values.
4. In `measurements.csv`, `contrast_ratio` is the unrounded dimensionless C and `delta_ratio` is C minus that recording's 100% C. Multiply by 100 for the displayed units. Inspect the window count, minimum mean and endpoint counts in RGB order. Review flagged regions for possible clipping or dark background. A code of 0 or 65535 alone does not establish clipping. A window of zero mean invalidates the entire score at that scale. Missing references leave absolute values available. See `comparisons.csv` for omission reasons. Session medians use complete series separately per scale, role and object.

For each complete stride-one square, compute the population standard deviation of stored intensity (0.2126 R + 0.7152 G + 0.0722 B) divided by its mean. Take the median across all windows, averaging the central two for even counts. No smoothing, gamma adjustment, padding or noise correction is applied. At 5 px the three ROI sizes yield 120, 48 and 784 overlapping windows. They are dependent samples. Noise, texture and shading can all raise C. Interpret changes within a recording alongside S and N where available.

An independent scalar check uses integer codes J = 2126 R + 7152 G + 722 B and computes sqrt(n ΣJ² − (ΣJ)²) / ΣJ. The verifier checks the original pixels, every mean and ratio, the median and signed changes. See `run.json` for metric IDs, fixed settings, tolerances, counts and discrepancies. Numerical agreement alone cannot establish suitability for a particular feature.

## Planetary analysis

1. Use a `main` recording with object ID `jupiter` or `saturn`. Review the same two rectangles across every stack and save the review. Use one **detail** rectangle of 14 × 16 pixels for Jupiter or 10 × 12 for Saturn (width × height). Use one separate **on-object noise** rectangle of 8 × 8 pixels on a smooth illuminated part of the disk. Check alignment and avoid the limb, rings, shadows and clipped pixels.
2. Select **Planetary · verified sharpness and noise (D74)** before **Analyze and save**, or pass `--profile planetary` to `afs analyze`. The two measurements have independent support checks. Overlap invalidates both. Pilot and lunar recordings are excluded. The profile applies the formulas to user-selected sessions and percentages. Numerical verification does not establish scientific suitability for a new session. The original protocol used 5, 10, 25, 50, 75 and 100%.
3. Open **View saved run**. Inspect measurements, comparisons and exclusions. Changes are unrounded scores minus the same recording's 100% score. Missing references leave absolute scores available. On a complete eligible set, the Pareto front retains settings for which no other setting increases sharpness or decreases noise without worsening the other criterion.

Both metrics use binary64 intensity `0.2126 R + 0.7152 G + 0.0722 B` in stored RGB16 codes without display adjustments, normalization or padding.

- **S** (`planet.gradient.v1`, code²/px²) averages `Gx² + Gy²` after a unit-sum 3 × 3 Gaussian (σ = 0.5 px) and Sobel derivatives divided by eight. The valid centers number 120 for Jupiter and 48 for Saturn. Contrast and fluctuations can also raise S.
- **N** (`planet.residual.v1`, code units) uses residuals after an unweighted quadratic fit on coordinates centered at 3.5 with terms 1, x, y, x², xy and y². Each component is half the mean squared residual difference at one offset. Offsets (1,0), (0,1), (1,1), (1,−1), (2,0), (0,2) have 56, 56, 49, 49, 48, 48 valid pairs respectively. N is the square root of the equally weighted component mean. Texture, shading and correlated fluctuations can affect this proxy for noise.

A second implementation indexes the same decoded pixels separately, uses scalar filter sums, orthogonal projection and enumeration of pixel pairs. It checks intermediate arrays and scores against the larger of the absolute tolerance and the relative tolerance times the larger magnitude. Changes allow the sum of both score tolerances plus one unit in the last place per subtraction. These limits apply only to verification. Both paths share the TIFF decoder and reviewed coordinates.

Inspect `run.json` for metric settings, tolerance pairs, six squared components, stage counts, maximum discrepancies and both calculations. A failed check withholds the affected score or change and blocks the full front. Other verified pairs remain available. Check `diagnostics` for verified scores, verified changes (including the reference) and failures. A completed run can include exclusions.

## Stack recommendations

1. Open a completed planetary run or a verified D74 publication under **Saved runs**. Choose **Recommendations** and a recording. The star and bold **Recommended** rows mark the choice and any exact ties. The highlighted row sets the comparison target. Both the interactive plot and exported figures show sharpness S horizontally and noise N vertically. Hover over a rounded number for the stored value.
2. Select a strategy. **Balanced** starts at 5%. Change **Allowed S loss** from 0 to 100% to update the choice immediately. The sensitivity line always shows Balanced at 0, 1, 2, 5 and 10%. These actions use saved values only.
3. Select an alternative row and click **Compare recommendation with highlighted row…**. Both selectors are editable through their lists. Scroll to zoom and right-drag to pan both images together. For historical or relocated files use **Locate TIFF…** on each side. The viewer checks the saved SHA-256 before decoding. Missing images do not affect decisions.
4. Choose **Export all…** to save a new CSV outside the run or publication. This includes all recordings at the current preference and the five Balanced sensitivity settings for each eligible recording. Existing snapshots, figures and measurements remain unchanged.

The A24 rule uses the verified front of each complete main Jupiter or Saturn recording independently. Missing verification, incomplete settings, failed checks or inconsistent membership withhold the choice. Diagnostics, pilots and lunar stacks have no recommendation. The application preserves exact ties and uses unrounded values.

| Strategy | Decision on the front |
|---|---|
| Maximum sharpness | Highest S, then lowest N |
| Balanced | Lowest N with S ≥ Smax × (1 − t/100), including equality at the chosen tolerance t |
| Minimum noise | Lowest N, then highest S |

The threshold compares the exact binary scores with the decimal preference. The tolerance expresses an acceptable change in gradient strength and has no perceptual calibration. Relative to the maximum-sharpness choice, S loss is 100 × (Smax − S) / Smax, blank when Smax is zero. ΔN is N minus the baseline N in code units. Negative ΔN indicates a lower noise proxy. These comparisons use a different baseline from the original 100% paired changes.

Run the same selection from PowerShell with a saved run directory, its `run.json` or a verified D74 `manifest.json`.

```powershell
.\.venv\Scripts\afs.exe recommend 'D:\MyStudy\results\RUN_ID' --strategy balanced --tolerance 5 --output choices.csv
```

Other strategy names are `maximum-sharpness` and `minimum-noise`. Omit `--output` to print UTF-8 CSV. Filter `scenario=selection` and `status=recommended` for current choices. Rows marked `alternative` retain the scores and front flag. An `unavailable` row gives the reason for withholding a recommendation. The run ID, object, session, recording and role identify the source.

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

## Development checks

```powershell
uv sync --locked --extra gui
uv run --no-sync ruff check src tests
uv run --no-sync ruff format --check src tests
uv run --no-sync pytest -q tests
```

The tests use synthetic fixtures. For programmatic access see the [workflow](src/astronomical_frame_selection/workflow.py), [metric catalog](src/astronomical_frame_selection/analysis/metrics.py) and [saved-run implementation](src/astronomical_frame_selection/runs.py).

## Repeatability (H3)

1. In **Repeatability → Add sources…**, select completed Planetary, Lunar or Contrast `run.json` files or a verified D74 publication `manifest.json`. Add further folders separately. The application reads saved evidence without opening TIFFs. Inspect the selected row for source metadata, flags and method errors.
2. Before looking at results, freeze the percentages including 100 and group comparable recordings. Enter the observing date (YYYY-MM-DD) and one event ID per observing night for each target, even across midnight. Use separate strata for incompatible acquisition, processing, scale, ROI classes or lunar illumination. Check Jupiter belt transitions, Saturn disk shading and matching lunar formations manually. Exclude pilots and technical material. Review registration and placement flags.
3. Set **Review** to `include` or `exclude`. Explain exclusions, lunar eligibility, D74 compatibility and resolved warnings in **Note**. Use **Missing event…** with date, ID, stratum and reason for a planned night without usable sources. An excluded row alone does not reserve a night. Save the plan under a new filename outside the source folders. Keep private plans local as they contain paths and metadata.
4. Choose **Review results**. Inspect Coverage and Exclusions before Summary, Sessions, Pairs and Influence. Exclusions lists issues across all groups. Use **All scopes** for supplementary single-metric results. The chart shows recording changes, session medians and signs. Changing either neutral band previews sensitivity from cached evidence. Both default to zero.
5. **Export report…** rechecks the sources and writes a new folder. Keep the plan (`h3.json`), primary CSV tables, PNG/PDF figures, `sensitivity.json` and checksums with runtime details in `report.json`. Reopen a plan with **Open plan…**. Changed included files require renewed review.

PowerShell equivalents, using example paths

```powershell
$afs = '.\.venv\Scripts\afs.exe'
& $afs repeatability --draft .\night1\run.json .\night2\run.json --output-root .\reports
# Review reports\h3-draft.json in the desktop app and save as reports\reviewed.json.
& $afs repeatability --manifest .\reports\reviewed.json --output-root .\reports
```

For manual JSON editing, retain source identity and hashes. Edit `event`, `date`, `stratum`, `review` and `note` per row. Set `percentages`, `sharpness_band` and `noise_band` at plan level. Relative source paths resolve from the plan directory. A missing row has target, event, date, stratum, review set to missing and note, with no source.

**Interpretation.** For each target, stratum and setting below 100%, subtract the same recording's 100% score before taking session medians. Joint S and N use the same complete recordings across the exact planned grid. Each event has equal weight. An unordered pair agrees when both corresponding signs match and are nonzero. Any opposite signs conflict. Remaining pairs are indeterminate and stay in the denominator. One event has no rate, two give preliminary evidence. Aim for at least three comparable events with three or four recordings each. Check partial coverage and mixed signs even when all observed pairs agree.

Primary signs use exact zero. Sensitivity treats absolute changes up to the selected bands as neutral (S in code²/px², N in code). Influence omits each recording in turn. Contrast changes in percentage points and planetary Pareto counts are supplementary. Only Pareto counts include 100%. The report is descriptive and does not decide the hypothesis.

### O1 · Quick Compare

Drop two or more comparable TIFFs together. Confirm suggested percentages only after checking them. Draw disjoint detail and noise regions and review all variants. Compare displays absolute S, N and C, signed changes for fully labeled sets with a reference, green front members and starred A24 choices. Lunar selection is disabled. Save as project stores a separate exploratory JSON with links and hashes. Reopening requires fresh review to avoid carrying exploratory decisions into research. Export writes JSON and SVG.

### O2 · Guide ROI placement

Draw a rough region on the left basis, choose its purpose and use Suggest selected ROI. Within ±4 pixels of its centered standard footprint the helper checks a two-pixel margin, illumination and variation across nine tiles. It uses only one image to avoid ranking by comparison results. It cannot recognize rings, limbs or lunar terrain reliably. Start inside the disk away from rings or on illuminated terrain, adjust the pending overlay and verify every variant manually.

### O3 · Export saved evidence to XLSX, SVG and PDF

Use XLSX / SVG / PDF in Saved runs for native snapshots or in Repeatability after review for a separate H3 bundle. Choose an external folder. The report uses saved scores, all A24 strategies with the default Balanced preference, and available hash-checked input pairs for illustration. Missing images do not prevent export. Use snapshot.json for full precision and provenance. The original D74 publication stays on its read-only path.

### O4 · Review processing logs and save project revisions

Select a recording and choose Edit copy / import logs. Preview single-source PIPP 2.5.9 summaries, AutoStakkert 4 session files or single-file processing logs. Verify source names before applying. Conflicts preserve existing values. Log history stores paths, hashes and recognized fields. Configured percentages never set contributor counts. Edit project notes and JSON metadata, or replace links in a new sibling registry. Replacements invalidate ROI and old stack metadata. Review and validate the revision before analysis.

### O5 · Check alignment and extend exploratory previews

Quick Compare accepts matching uncompressed RGB8 files for display only. RGB16 remains mandatory for scores. An exploratory guard checks a 32 px neighborhood near detail against the first file over ±4 px. Ambiguous or shifted peaks, correlation below 0.7 or a mean ratio outside 0.8–1.25 suppress selection. These conservative heuristics require visual confirmation. Automatic registration was deferred because a local translation cannot establish common scale or geometry. No resampling enters measurements. Import, measurement and report generation use background work.

### O6 · Portable desktop

See [Windows installation and rebuild](INSTALL.md#portable-windows-x64--020). The one-folder PyInstaller distribution includes Qt, plotting and workbook support. Keep the whole directory together. Source installs still provide the CLI.
