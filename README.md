# Astronomical Frame Selection

Compare unsharpened RGB16 TIFF stacks from the same recording at different frame retention settings. Review matching regions side by side, validate a collection and export diagnostic measurements, tables and plots. Stacking takes place in external software.

**Current scope.** The desktop and command-line interfaces measure the mean red-channel value for the whole stack and each verified detail region. They calculate changes from the same recording's 100% stack. These diagnostics cannot establish sharpness, noise or an optimal retention percentage. Study-specific Python routines are restricted to their original pilot identifiers and regions.

## Install on Windows

Use Git, 64-bit Python 3.12 and uv. Run these commands in PowerShell.

```powershell
git clone https://github.com/c1eslvk/astro-stacking.git
Set-Location astro-stacking
uv sync --locked --no-dev --extra gui
.\.venv\Scripts\afs-gui.exe
```

For a command-line installation only, use `uv sync --locked --no-dev`. Keep the source folder with its editable installation. The app requires no private data, external study scripts or research documents.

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
2. In **Validate and analyze**, choose the current recording or all recordings. For a valid empty registry, only **All recordings** is available for execution. **Validate** inspects the registry, TIFF headers, SHA-256, duplicate inputs, geometry and stored reviews. It leaves the output folder untouched.
3. Choose an output folder (default `results/` under the working directory) and select **Analyze and save**. The GUI and CLI use the same red-channel diagnostics.
4. The progress bar refers to the current stage. **Cancel** requests a stop at a checkpoint. Wait for the final status before closing. A cancelled analysis can contain measurements and only some of the exports. **View saved run** opens the finished or cancelled analysis.
5. To reopen a historical CLI or desktop run, use **Saved runs** even without a registry. Choose **Browse output folder** and select a run ID, or open its `run.json`. Check the status, findings and saved inputs. Select a table and filter by ID, metric or reason. Pareto rows appear only when the saved run includes front membership.
6. **Figures** shows saved PNG pages. Use **Fit** or **1:1** and drag to pan. Select a published CSV, PNG or PDF below the tabs and copy it to a separate folder. The browser refuses to write into a run directory or overwrite a file.

Changing the registry, recording, ROI, scope or output folder resets the execution status and **View saved run** shortcut. Existing runs remain available under **Saved runs**.

The browser checks new exports against the SHA-256 values in their snapshot before preview or copy. Missing or mismatched files leave the saved tables accessible. Older snapshots have no checksums. The browser checks their CSV headers, row counts and run IDs and flags their figures as unverified.

## Command line

From the checkout, replace the example path with your study folder.

```powershell
$registry = 'D:\MyStudy\experiment.json'
.\.venv\Scripts\afs.exe validate --registry $registry --all
.\.venv\Scripts\afs.exe analyze --registry $registry --recording jupiter night-01 capture-01 --output-root results
```

Choose `--all` or `--recording` with either one unique local ID or three IDs in object, session, recording order. Relative TIFF paths start at the registry directory. Relative output roots start at the working directory and default to `results/`.

Read redirected stdout and stderr as UTF-8. On Windows, supply ordinary paths for long registry, TIFF and output locations. The application adds extended-length prefixes internally for file access.

`validate` reports registry findings, file presence, TIFF headers, geometry and saved region verification without creating a run. Pixel decoding happens during `analyze`, which repeats inspection and saves a run.json snapshot and exports. Analysis writes the absolute directory path to stdout and sends progress, findings and termination details to stderr.

| Exit | Meaning |
|---|---|
| 0 | Completed, possibly with local findings or exclusions |
| 1 | Operational failure, such as an unreadable registry or output failure |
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
