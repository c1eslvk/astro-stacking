# Astronomical Frame Selection for Windows

This source release includes the application, tests, Python version selection, project metadata, dependency lock and a release manifest. Use 64-bit Windows, CPython 3.12 and uv. Installation needs access to the locked packages through a package index or an existing uv cache. The application measures diagnostic red-channel means. Scientific metric selection awaits the pilot.

## Check the archive

Compare the ZIP's SHA-256 with the published verification record before extracting it. In PowerShell, replace the example filename with the downloaded archive name.

```powershell
Get-FileHash -Algorithm SHA256 .\astronomical-frame-selection-0.1.0-0a2c226-windows-source.zip
```

Extract the archive into a new writable directory. Open PowerShell in the extracted folder containing `pyproject.toml`. Check the package identity and the extracted files.

```powershell
$release = Get-Content -Raw .\RELEASE.json | ConvertFrom-Json
$release | Select-Object version, source_commit, lock_sha256
foreach ($file in $release.files.PSObject.Properties) {
    $actual = Get-FileHash -LiteralPath $file.Name -Algorithm SHA256 -ErrorAction Stop
    if ($actual.Hash -ne $file.Value) { throw "File mismatch $($file.Name)" }
}
```

## Install one profile per extraction

Run one of the following commands in the extracted project root. For independent CLI and desktop installations, extract a second copy into another directory. uv creates a local `.venv` in each root. Both profiles use the supplied lockfile and omit development tools.

**CLI only**

```powershell
uv sync --locked --no-dev
.\.venv\Scripts\afs.exe --help
```

**Desktop including the CLI**

```powershell
uv sync --locked --no-dev --extra gui
.\.venv\Scripts\afs-gui.exe
```

Keep each extracted source directory and its environment together. The installation is editable. After moving or replacing the source, create a fresh environment. Running plain `uv sync` can change the installed profile.

## Use external data and results

Keep the registry, TIFFs and output folder outside the installation. Set the example paths to an existing version-1 registry and a writable output location. The registry anchors relative TIFF names. The working directory anchors relative command arguments and the default `results` folder.

```powershell
$bin = (Resolve-Path .\.venv\Scripts).Path
$registry = 'D:\Experiment\experiment.json'
$output = 'D:\Experiment\results'
& "$bin\afs.exe" validate --registry $registry --all
& "$bin\afs.exe" analyze --registry $registry --all --output-root $output
```

Validation inspects headers, geometry and stored reviews. Analysis writes a new run directory and prints its path. To select one recording, replace `--all` with `--recording OBJECT SESSION RECORDING` using the registry IDs. Check the final status, findings and exclusions in `run.json`. A completed diagnostic run can include unavailable measurements.

In the desktop installation, start `.\.venv\Scripts\afs-gui.exe` with an optional registry path. Under **Saved runs**, open the CLI run's `run.json` or select its ID under **Browse output folder**. Inspect the tables, findings, figures and saved inputs. Live data are unnecessary for historical browsing. Use **Stack review** to edit ROI and **Validate and analyze** to run the same diagnostics. Saving ROI changes the registry. TIFFs remain read-only.

## Retain provenance

Keep the archive, its independently recorded digest, `RELEASE.json` and `uv.lock` with the study record. Record the archive digest alongside each run ID. The ZIP contains no Git repository. The run snapshot records the package version and lock digest in this source installation, with null Git commit and dirty fields. Use the manifest's full source revision to distinguish builds sharing a package version. File digests check consistency with that manifest. They do not authenticate its publisher.
