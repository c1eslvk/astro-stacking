# Windows source release 0.1.0 · 0a2c226

Verified locally on 13 December 2026 for [M11](IMPLEMENTATION_PLAN.md#m11--versioned-windows-release). See [installation and use](WINDOWS_INSTALL.md) for the CLI and desktop profiles. This is the locked source distribution selected in [A20](DECISION_LOG.md#software-architecture). Standalone delivery remains conditional under [O13](OPEN_QUESTIONS.md).

The author approved M11 on 13 December 2026 after the [corrective pass](#corrective-verification) resolved M11-F01. Verify the full ZIP digest before extraction. A CRC check alone cannot detect missing members.

## Release identity

| Item | Value |
| --- | --- |
| Package | `astronomical-frame-selection` 0.1.0 |
| Application revision | [0a2c226954228a41ee85f0d561ecddf200893651](https://github.com/c1eslvk/astro-stacking/commit/0a2c226954228a41ee85f0d561ecddf200893651) |
| File | `astronomical-frame-selection-0.1.0-0a2c226-windows-source.zip` |
| ZIP SHA-256 | `491508849d2348c25c288a54c0f333fb8513aa71770ffef5e3b4fe4db41b749e` |
| Lock SHA-256 | `84265e96981c5d7c223b9bfde39ecc9f44b65274f8c9675942f843965d04f17d` |
| System | Windows 11 build 26300, AMD64, CPython 3.12.0, uv 0.12.17 |
| Runtime libraries | NumPy 2.5.5, tifffile 2026.11.26, Matplotlib 3.11.2, desktop PySide6 6.12.1 |

The revision identifies the approved M10 application. The M11 builder and installation guide are maintained separately. The package version alone cannot distinguish this build from earlier milestones. The extracted source has no Git metadata. Both saved analyses recorded the package version and lock digest, with null commit and dirty fields. Retain the ZIP digest and manifest alongside the run IDs to identify the exact source.

## Rebuild from the repository

With Git and Python 3.12, run the following from the project root containing the [builder](../scripts/build_windows_release.py) and the matching [installation guide](WINDOWS_INSTALL.md). Choose a new output directory if the archive already exists.

```powershell
python scripts/build_windows_release.py 0a2c226954228a41ee85f0d561ecddf200893651 --output results/rebuild
```

The builder reads Git blobs for `src/`, `tests/`, `.python-version`, `pyproject.toml` and `uv.lock`. It includes the current UTF-8 installation guide with LF line endings as `INSTALL.md` and generates `RELEASE.json` with the full commit and SHA-256 values for all other files. The archive excludes the thesis, local environments, experimental inputs, results and Git history. All 40 revision-controlled payload files matched their Git blob IDs. A second build in another directory reproduced the ZIP byte for byte.

The builder writes a temporary ZIP on the destination volume. It closes the file, checks the ordered list of members and compares their contents byte for byte with the intended payload and manifest. On Windows a single rename publishes the archive only if the destination is free. If another build has already published that name, the command fails without changing the existing archive.

## Verification record

Three separate extractions outside the checkout started without virtual environments. Each used its own `.venv` and imported the project from that extraction. All three passed `uv pip check`. The two runtime profiles had neither pytest nor Ruff.

| Profile | Installation and checks | Outcome |
| --- | --- | --- |
| CLI | `uv sync --locked --no-dev`. Ran `afs.exe --help`, `validate` and `analyze` without PySide6. | Validation inspected four recordings, reported the expected missing variant and created no run directory. Analysis of `moon s first` completed. |
| Desktop | `uv sync --locked --no-dev --extra gui`. Started native `afs-gui.exe` with the relative registry path. | The window title matched the synthetic registry. Normal close returned exit code 0. |
| Desktop interaction | Exercised the installed GUI entry point separately using the offscreen Qt event loop. Opened the CLI run by ID, selected comparisons and displayed both PNG pages. | All ten CSV, PNG and PDF exports passed checksum checks. A separate desktop analysis matched the CLI settings, recording evidence and all six tables after accounting for the new run ID. |
| Regression | `uv sync --locked --extra gui`, then `.\.venv\Scripts\python.exe -I -m pytest -q -rs` and both Ruff checks. | 283 passed, zero skipped. Lint and formatting passed. |

### Synthetic evidence

The [deterministic registry fixture](../tests/test_workflow.py) generated seven RGB16 TIFFs for four recordings. The registry lived in `Synthetic Łódź`, separate from both installations and the launch directory. The launchers received a relative registry path. The registry contained relative TIFF names. Both analyses wrote to separate relative output folders under the working directory. File hashes confirmed that the installations, registry and TIFFs retained their original contents.

For the selected recording, the 25% stack and verified detail region each returned 501 ADU. The corresponding 100% values were 900 ADU. The expected signed change was 501 − 900 = −399 ADU, with zero at the reference. These are diagnostic red-channel means on synthetic inputs. Image-quality validity, pilot configuration and performance on observations remain open.

| Evidence | Identifier |
| --- | --- |
| Registry SHA-256 | `3f678054c588a0503a4da2d9dd89b36bc4732ad009eeb518cf7986525bc364a7` |
| CLI run | `20261213T175333Z-8e2a0e069dc7425eb6baeaa00503d3c8` |
| Desktop run | `20261213T175421Z-25efb802e89c44b4a200c9ad5c8e07a3` |

The local archive is under `results/releases/`. Byte-checked copies of the synthetic inputs and both output directories are under `results/releases/verification-0a2c226/`. The snapshots retain their original temporary paths. Open the copied run directories in **Saved runs** for historical inspection. These local artifacts are excluded from Git.

## Corrective verification

13 December 2026 · The [builder regression suite](../scripts/test_windows_release.py) runs in the checkout with `python -m pytest -q scripts/test_windows_release.py`. It covers a fourth-member write error, silently omitted and altered members, immediate retry, an existing release and a competing publisher. Four cases reproduced failures before correction. All five passed afterwards.

Two builds with the corrected tool reproduced the exact ZIP identified above. Both the original archive and verification outputs were preserved. All 40 Git blobs matched, and the 42-member archive passed membership, CRC and manifest checks. The builder and its tests are repository tools outside the application ZIP. The complete checkout suite passed 288 tests. A new regression extraction passed the 283 packaged tests. Neither suite skipped any tests. Ruff lint and format checks passed in both environments.

The three profiles above were installed again from the rebuilt ZIP into independent temporary directories outside the checkout. All passed `uv pip check`. The Qt-free CLI validated four recordings without creating output, then analyzed `moon s first`. The native GUI launcher opened the synthetic registry from another working directory and closed with exit code 0. The installed desktop entry point opened the new CLI run by ID offscreen, displayed both figure pages and repeated the analysis.

| Corrective run | Identifier |
| --- | --- |
| CLI | `20261213T180929Z-59c3e040060a41c3bd11533f6b80639e` |
| Desktop | `20261213T180935Z-6fb6cc3d0bb7445d98837f5cae2926f6` |

The registry digest matched the original fixture. Source files, lockfiles, registry and TIFFs retained their hashes. Independent checks of the selected TIFFs reproduced 501 and 900 ADU for both the whole image and detail rectangle. Both runs reported −399 ADU at 25% and zero at the reference. Settings, recording evidence and all six tables agreed after accounting for the run IDs. All 20 export hashes matched. The rebuilt archive and byte-checked evidence copies are under `results/releases/m11-corrective/`, separate from the original verification.
