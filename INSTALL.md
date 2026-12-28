# Windows source installation

Use 64-bit Windows, CPython 3.12 and uv. Installation needs the locked packages in the uv cache or access to a package index. Keep this archive and its independently supplied SHA-256 with the study record.

## Verify and install

1. In PowerShell, run `Get-FileHash -Algorithm SHA256` followed by the ZIP path. Compare the digest with the release record before extraction.
2. Extract into a short writable directory such as `C:\AFS` to avoid Windows path limits. Open PowerShell in the folder containing `pyproject.toml`. Check the revision and all listed files.

```powershell
$release = Get-Content -Raw .\RELEASE.json | ConvertFrom-Json
$release | Select-Object version, source_commit, lock_sha256
foreach ($file in $release.files.PSObject.Properties) {
    $actual = Get-FileHash -LiteralPath $file.Name -Algorithm SHA256 -ErrorAction Stop
    if ($actual.Hash -ne $file.Value) { throw "File mismatch $($file.Name)" }
}
```

3. For desktop and CLI, run the following commands. For CLI alone use `uv sync --locked --no-dev` instead and skip the GUI launch.

```powershell
uv sync --locked --no-dev --extra gui
.\.venv\Scripts\afs-gui.exe
```

Keep the editable source and its environment together. Reinstall after moving the folder. Store input data, projects and results outside the installation. Retain RELEASE.json with the run ID because an extracted installation has no Git revision in its run snapshot.

## Prepare a lunar recording

For a Moon pilot use the [lunar instructions](METRICS.md#lunar-analysis). Select a verified 32 × 32 detail ROI and a disjoint 16 × 16 smooth on-object ROI. Select **Lunar** or use `--profile lunar`. The profile measures sharpness, residual variation and contrast together. Lunar recommendations remain disabled pending scientific validation.

## Prepare a planetary recording

1. Follow [Create a project](GUIDE.md#create-a-project-on-the-desktop) to add a main Jupiter or Saturn recording. Map one aligned, unsharpened, uncompressed RGB16 TIFF per configured retention percentage including 100%.
2. In **Stack review**, check alignment and coverage on every stack. Use a detail rectangle of 14 × 16 pixels for Jupiter or 10 × 12 for Saturn and a separate 8 × 8 on-object noise rectangle on a smooth illuminated area. Choose **Verify and save…**. CLI users need a registry with the saved review.
3. In **Validate and analyze**, validate the scope and explicitly select **Planetary** before **Analyze and save**. The default diagnostic profile measures red-channel means. It cannot recommend a stack. For local contrast on Jupiter, Saturn or the Moon choose **Contrast · local RMS (H2)** or pass `--profile contrast`. It needs one verified detail ROI (14 × 16, 10 × 12 or 32 × 32 pixels respectively). See [contrast analysis](METRICS.md#local-contrast-h2). The Moon has no planetary recommendation.
4. Choose **View saved run → Recommendations**. Review the trade-off, compare images and use **Export all…** for a separate decision CSV. Use **Saved runs** to reopen a previous analysis without measuring again.

## Use the CLI

With a reviewed registry, set the paths below to your study folder. Each analysis creates a new run. For existing results, set `$run` to the saved run directory and execute only the recommendation command with a new CSV destination.

```powershell
$afs = (Resolve-Path .\.venv\Scripts\afs.exe).Path
$registry = 'D:\MyStudy\experiment.json'
$output = 'D:\MyStudy\results'
& $afs validate --registry $registry --all
if ($LASTEXITCODE -ne 0) { throw "Validation failed" }
$run = & $afs analyze --registry $registry --profile planetary --all --output-root $output
if ($LASTEXITCODE -ne 0) { throw "Check analysis status and findings" }
& $afs recommend $run --strategy balanced --tolerance 5 --output (Join-Path $output 'choices.csv')
```

Review validation findings even when the exit code is zero. Incomplete or unverified recordings can have exclusions. Inspect run.json, the CSV tables and PNG/PDF figures in the run folder. See [Stack recommendations](METRICS.md#stack-recommendations) for alternatives, sensitivity settings and unavailable results.

## Compare observing nights

Use **Repeatability** with saved run files. Follow [the review and export instructions](GUIDE.md#repeatability-h3) or run `& $afs repeatability --help` for CLI options. No further image measurements or packages are required.

The GUI extra includes XlsxWriter for local report generation. Refresh an existing installation with `uv sync --locked --extra gui`.

## Portable Windows x64 · 0.3.0

The portable PyInstaller build includes Qt, plotting and workbook support. It runs without a separate Python or uv installation. The CLI is available with a source installation.

1. Compare the output of `Get-FileHash .\AFS-0.3.0-win64.zip -Algorithm SHA256` with the adjacent `.sha256` file.
2. Extract the entire ZIP to a writable data drive. Keep the folder together, including `_internal`.
3. Open **Astronomical Frame Selection.exe** and choose a separate folder for projects and results.

To build locally on Windows x64 with Python 3.12 and uv, run `.\packaging-windows\build.ps1` from PowerShell in the repository. Prepare E:\PracaMagisterska first. The script uses a locked environment in build, caches in temp, and a fresh releases subdirectory. A synthetic self-check runs before compression. The program is unsigned. Dependency notices are in Dependencies.txt and licenses. No study data is included.
