# Measurement reference

[Overview](README.md) / [Stack review](GUIDE.md#desktop-stack-review) / [Command line](GUIDE.md#command-line) / [Repeatability](GUIDE.md#repeatability-h3)

The desktop and CLI use the same analysis engine. The default **Diagnostic** profile reports the mean red-channel value for the whole stack and each verified detail region. Select a profile below for scientific measurements.

| Profile | Target | Detail ROI | On-object noise ROI |
| --- | --- | --- | --- |
| [Planetary](#planetary-analysis) | Jupiter | 14 × 16 | 8 × 8 |
| [Planetary](#planetary-analysis) | Saturn | 10 × 12 | 8 × 8 |
| [Lunar](#lunar-analysis) | Moon | 32 × 32 | 16 × 16 |
| [Contrast](#local-contrast-h2) | All three | Same as above for each target | None |

Sizes are width by height in pixels. Use the same verified regions across each recording. Changes use the 100% stack as the reference. [Stack recommendations](#stack-recommendations) compare alternatives with the sharpest eligible planetary stack.

## Planetary analysis

1. Use a `main` recording with object ID `jupiter` or `saturn`. Review the same two rectangles across every stack and save the review. Use one **detail** rectangle of 14 × 16 pixels for Jupiter or 10 × 12 for Saturn (width × height). Use one separate **on-object noise** rectangle of 8 × 8 pixels on a smooth illuminated part of the disk. Check alignment and avoid the limb, rings, shadows and clipped pixels.
2. Select **Planetary · verified sharpness and noise (D74)** before **Analyze and save**, or pass `--profile planetary` to `afs analyze`. The two measurements have independent support checks. Overlap invalidates both. Pilot and lunar recordings are excluded. The profile applies the formulas to user-selected sessions and percentages. Numerical verification does not establish scientific suitability for a new session. The original protocol used 5, 10, 25, 50, 75 and 100%.
3. Open **View saved run**. Inspect measurements, comparisons and exclusions. Changes are unrounded scores minus the same recording's 100% score. Missing references leave absolute scores available. On a complete eligible set, the Pareto front retains settings for which no other setting increases sharpness or decreases noise without worsening the other criterion.

Both metrics use binary64 intensity `0.2126 R + 0.7152 G + 0.0722 B` in stored RGB16 codes without display adjustments, normalization or padding.

- **S** (`planet.gradient.v1`, code²/px²) averages `Gx² + Gy²` after a unit-sum 3 × 3 Gaussian (σ = 0.5 px) and Sobel derivatives divided by eight. The valid centers number 120 for Jupiter and 48 for Saturn. Contrast and fluctuations can also raise S.
- **N** (`planet.residual.v1`, code units) uses residuals after an unweighted quadratic fit on coordinates centered at 3.5 with terms 1, x, y, x², xy and y². Each component is half the mean squared residual difference at one offset. Offsets (1,0), (0,1), (1,1), (1,−1), (2,0), (0,2) have 56, 56, 49, 49, 48, 48 valid pairs respectively. N is the square root of the equally weighted component mean. Texture, shading and correlated fluctuations can affect this proxy for noise.

### Numerical checks

A second implementation indexes the same decoded pixels separately, uses scalar filter sums, orthogonal projection and enumeration of pixel pairs. It checks intermediate arrays and scores against the larger of the absolute tolerance and the relative tolerance times the larger magnitude. Changes allow the sum of both score tolerances plus one unit in the last place per subtraction. These limits apply only to verification. Both paths share the TIFF decoder and reviewed coordinates.

Inspect `run.json` for metric settings, tolerance pairs, six squared components, stage counts, maximum discrepancies and both calculations. A failed check withholds the affected score or change and blocks the full front. Other verified pairs remain available. Check `diagnostics` for verified scores, verified changes (including the reference) and failures. A completed run can include exclusions.

## Stack recommendations

1. Open a completed planetary run or a verified D74 publication under **Saved runs**. Choose **Recommendations** and a recording. The star and bold **Recommended** rows mark the choice and any exact ties. The highlighted row sets the comparison target. Both the interactive plot and exported figures show sharpness S horizontally and noise N vertically. Hover over a rounded number for the stored value.
2. Select a strategy. **Balanced** starts at 5%. Change **Allowed S loss** from 0 to 100% to update the choice immediately. The sensitivity line always shows Balanced at 0, 1, 2, 5 and 10%. These actions use saved values only.
3. Select an alternative row and click **Compare recommendation with highlighted row…**. Both selectors are editable through their lists. Scroll to zoom and right-drag to pan both images together. For historical or relocated files use **Locate TIFF…** on each side. The viewer checks the saved SHA-256 before decoding. Missing images do not affect decisions.
4. Choose **Export all…** to save a new CSV outside the run or publication. This includes all recordings at the current preference and the five Balanced sensitivity settings for each eligible recording. Existing snapshots, figures and measurements remain unchanged.

### Selection rules

The A24 rule uses the verified front of each complete main Jupiter or Saturn recording independently. Missing verification, incomplete settings, failed checks or inconsistent membership withhold the choice. Diagnostics, pilots and lunar stacks have no recommendation. The application preserves exact ties and uses unrounded values.

| Strategy | Decision on the front |
|---|---|
| Maximum sharpness | Highest S, then lowest N |
| Balanced | Lowest N with S ≥ Smax × (1 − t/100), including equality at the chosen tolerance t |
| Minimum noise | Lowest N, then highest S |

The threshold compares the exact binary scores with the decimal preference. The tolerance expresses an acceptable change in gradient strength and has no perceptual calibration. Relative to the maximum-sharpness choice, S loss is 100 × (Smax − S) / Smax, blank when Smax is zero. ΔN is N minus the baseline N in code units. Negative ΔN indicates a lower noise proxy. These comparisons use a different baseline from the original 100% paired changes.

### Recommendations in PowerShell

Run the same selection from PowerShell with a saved run directory, its `run.json` or a verified D74 `manifest.json`.

```powershell
.\.venv\Scripts\afs.exe recommend 'D:\MyStudy\results\RUN_ID' --strategy balanced --tolerance 5 --output choices.csv
```

Other strategy names are `maximum-sharpness` and `minimum-noise`. Omit `--output` to print UTF-8 CSV. Filter `scenario=selection` and `status=recommended` for current choices. Rows marked `alternative` retain the scores and front flag. An `unavailable` row gives the reason for withholding a recommendation. The run ID, object, session, recording and role identify the source.

## Local contrast (H2)

1. Select **one detail ROI** on the unsharpened 100% stack and verify the same coordinates on every variant before viewing scores. Use object IDs `jupiter` (14 × 16 px, belt transition), `saturn` (10 × 12 px, disk excluding rings) or `moon` (32 × 32 px, textured illuminated relief). Sizes are width × height. Avoid sky, clipped areas and deep shadows. The lunar size needs observational validation. Record the feature and illumination for comparison across sessions.
2. Select **Contrast · local RMS (H2)** under **Validate and analyze**. Choose the scope and **Analyze and save**. The equivalent CLI command is `afs analyze --registry experiment.json --profile contrast --all --output-root results`. No noise ROI is required. Existing planetary measurements stay separate. This profile does not select winners.
3. In **Saved runs**, open **Measurements** and filter for `primary` (5 px) or `sensitivity` (3 and 7 px). Inspect **Figures** for each recording and session. With the saved contrast run open, return to **Stack review** and enable **Compare**. Matching verified images show primary C in percent and ΔC in percentage points. Editing the ROI hides those values.
4. In `measurements.csv`, `contrast_ratio` is the unrounded dimensionless C and `delta_ratio` is C minus that recording's 100% C. Multiply by 100 for the displayed units. Inspect the window count, minimum mean and endpoint counts in RGB order. Review flagged regions for possible clipping or dark background. A code of 0 or 65535 alone does not establish clipping. A window of zero mean invalidates the entire score at that scale. Missing references leave absolute values available. See `comparisons.csv` for omission reasons. Session medians use complete series separately per scale, role and object.

### Local RMS calculation

For each complete stride-one square, compute the population standard deviation of stored intensity (0.2126 R + 0.7152 G + 0.0722 B) divided by its mean. Take the median across all windows, averaging the central two for even counts. No smoothing, gamma adjustment, padding or noise correction is applied. At 5 px the three ROI sizes yield 120, 48 and 784 overlapping windows. They are dependent samples. Noise, texture and shading can all raise C. Interpret changes within a recording alongside S and N where available.

An independent scalar check uses integer codes J = 2126 R + 7152 G + 722 B and computes sqrt(n ΣJ² − (ΣJ)²) / ΣJ. The verifier checks the original pixels, every mean and ratio, the median and signed changes. See `run.json` for metric IDs, fixed settings, tolerances, counts and discrepancies. Numerical agreement alone cannot establish suitability for a particular feature.

## Lunar analysis

Use the **Lunar · sharpness, noise and contrast** profile for object ID `moon`. Pilot and main recordings remain separate. This profile is available for scientific validation. **No lunar rankings or recommendations** are enabled. Keep the original TIFFs read-only. Use one uncompressed RGB16 image per configured percentage before sharpening, with identical registration, sampling, output geometry and intensity coding.

1. In **Add recording**, record the lunar feature and phase / illumination when known. Select **pilot** for a new feasibility series. Record equipment and exposure. Use the same input frame pool and fixed processing settings. For the six-setting design use 5, 10, 25, 50, 75 and 100%.
2. In **Stack review**, choose the 100% image as basis. Select one cyan **Detail** region (32 × 32 px) on textured, illuminated terrain. Leave four pixels on each side for the translation check. Choose one disjoint amber **On object noise** region (16 × 16 px) on a nearby smooth plain with comparable illumination. Avoid sky, shadows, clipping, obvious relief, seams and edge fill. An optional green **Lunar control** region (16 × 16 px) on a second plain must be disjoint from both. Leave a one-pixel margin around the noise patch.
3. Check every variant with **Compare** and matched gain. Verify coverage, registration and valid source pixels before **Verify and save**. If no credible plain exists, omit the noise ROI. Missing, overlapping or incorrectly sized noise regions leave verified detail results available. Changed files or unverified coordinates require a new review.
4. Choose **Validate and analyze** → **Lunar** → **Analyze and save**, or use the command below with the path to your registry. Open the saved overview for review flags. See **Measurements**, **Comparisons** and **Figures** for scores and signed changes from 100%. With the run open, **Stack review** shows S, N, primary C and available changes beside matching previews. Review warnings before interpreting the session summaries.

```powershell
$registry = 'D:\MyStudy\experiment.json'
.\.venv\Scripts\afs.exe analyze --profile lunar --registry $registry --recording moon night-01 capture-01 --output-root results
```

### Lunar calculations

Stored intensity uses 0.2126 R + 0.7152 G + 0.0722 B. One decode supplies five measurements. S (`moon.gradient.v1`, code²/px²) averages squared Sobel gradient magnitude on 784 valid centers after one normalized 3 × 3 Gaussian (σ 0.5 px, Sobel divisor 8). N (`moon.residual.v1`, code units) uses residuals from a six-term quadratic fit centered at (7.5, 7.5). For offsets (1,0), (0,1), (1,1), (1,−1), (2,0), (0,2), take half the mean squared residual difference, then the square root of the equally weighted average of six components. Counts are 240, 240, 225, 225, 224 and 224 overlapping pairs. [Contrast](#local-contrast-h2) uses the same detail ROI, with 5 px primary and 3 and 7 px sensitivity windows. Scalar arithmetic independently checks nominal scores, intermediate arrays and signed changes. Missing 100% preserves absolute measurements. Session statistics require complete series separately per metric.

### Placement checks

In `measurements.csv`, read `value`, `lunar_delta` and `unit` together. Contrast is a ratio. The preview multiplies it by 100. Nominal S, N and primary C include rectangle coordinates, mean intensity, endpoint flags and placement trials. N includes six squared components. Each trial moves one pixel along an axis or uses a centered 8 × 8 noise patch or the optional second plain. `trial_deltas` compares identical perturbations to 100%. `sign_reversals` lists trials with opposite signs to the nominal change. These auxiliary diagnostics are outside the nominal scalar checks.

### Registration

The S row reports the best integer offset (x, y) in the tested image relative to the reference detail patch using Pearson correlation over ±4 px. A nonzero, tied, undefined or unavailable offset requires inspection. No automatic recentering occurs. Flags prompt manual review and do not by themselves remove numeric rows. Withhold unresolved cases from scientific interpretation. Verify feature correspondence visually even at zero offset. Shading and unresolved relief can affect N. It is not a calibrated detector-noise measurement.
