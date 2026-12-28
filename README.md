# Astronomical Frame Selection

How much detail do you keep when you stack the best 25% of frames instead of all of them? Compare Jupiter, Saturn and Moon images side by side, measure the same features and see how sharpness, noise and contrast change.

**[Windows installation](INSTALL.md) · [User guide](GUIDE.md) · [Measurements](METRICS.md) · [Command line](GUIDE.md#command-line)**

## Try your first comparison

Create the stacks in your usual stacking software. Start with two unsharpened, uncompressed **RGB16 TIFFs** from one recording, for example 25% and 100%. Keep alignment, dimensions, scale and processing identical.

1. Open **Quick Compare** and choose the target. Add both files and check the suggested percentages.
2. In **Select regions**, click a detailed feature and a separate smooth, illuminated area. Check both rectangles on every image.
3. Choose **Compare** and click a chart point or bar to inspect the corresponding images.

Press **F1** for offline help at any step. [Quick Compare](GUIDE.md#quick-compare) works without a research project.

## Install on Windows

Already have a ZIP? Follow the [portable desktop](INSTALL.md#portable-windows-x64--030) or [source ZIP](INSTALL.md#verify-and-install) instructions.

To run from Git, install Git, 64-bit Python 3.12 and uv, then open PowerShell.

```powershell
git clone https://github.com/c1eslvk/astro-stacking.git
Set-Location astro-stacking
uv sync --locked --no-dev --extra gui
.\.venv\Scripts\afs-gui.exe
```

For the CLI alone, use `uv sync --locked --no-dev` and run `.\.venv\Scripts\afs.exe --help`. Keep the checkout with its editable installation. The app runs without private datasets, study scripts or research documents.

## Run a study

In [Stack review](GUIDE.md#create-a-project-on-the-desktop), group recordings by target and session. Verify the regions on every stack, then choose a profile under **Validate and analyze**. The desktop and CLI default to **Diagnostic**, which reports mean red-channel values.

| What do you want to measure? | Profile |
| --- | --- |
| Sharpness and noise on Jupiter or Saturn, with [recommendations](METRICS.md#stack-recommendations) for eligible recordings | [Planetary](METRICS.md#planetary-analysis) |
| Local contrast on any of the three targets | [Contrast](METRICS.md#local-contrast-h2) |
| Lunar sharpness, noise and contrast, without rankings | [Lunar](METRICS.md#lunar-analysis) |

Open [Saved runs](GUIDE.md#inspect-results-and-historical-evidence) to inspect exclusions, tables and figures. Use [Repeatability](GUIDE.md#repeatability-h3) to compare changes across observing nights without reopening the TIFFs.

<details>
<summary><strong>Development checks and Python entry points</strong></summary>

```powershell
uv sync --locked --extra gui
uv run --no-sync ruff check src tests
uv run --no-sync ruff format --check src tests
uv run --no-sync pytest -q tests
```

The tests use synthetic fixtures. For programmatic access see the [workflow](src/astronomical_frame_selection/workflow.py), [metric catalog](src/astronomical_frame_selection/analysis/metrics.py) and [saved-run implementation](src/astronomical_frame_selection/runs.py).

</details>
