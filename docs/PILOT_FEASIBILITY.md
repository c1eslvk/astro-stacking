# Planetary pilot feasibility · 14 December 2026

**D22 update.** The author approved the high-precision route for pilot testing. Both [manual checks](pilot/MANUAL_CHECKS.md) are complete. See the [handover](PROJECT_HANDOVER.md) for current priorities. Full generation remains on hold. Jupiter DSCF5602 and Saturn DSCF5574 are approved pilot sources. The old lunar material is excluded. Only the two short compatibility stacks were generated during the subsequent manual checks. No comparison of retained percentages or scientific validation has been performed. See [decisions D04 and D19–D21](DECISION_LOG.md), [methodology](RESEARCH_METHODOLOGY.md) and [operating checklist](PILOT_READINESS.md).

## Acquisition

The author confirmed a Fujifilm X-T5 on a Sky-Watcher 150/750 Newtonian with an EQ3 equatorial mount, no motorized tracking, no dedicated astronomy camera and no remote shutter release. Recording starts before entry and ends after exit. Empty and partly occupied frames are intentional. The Barlow configuration, effective scale, observing conditions and camera clock accuracy remain unconfirmed.

| Field | Jupiter DSCF5602 | Saturn DSCF5574 |
|---|---|---|
| MOV frames decoded in presentation order | 3,810 | 8,760 |
| Frame rate, frames/s | 30000/1001 | 60000/1001 |
| Duration, s | 127.127 | 146.146 |
| Camera DateTimeOriginal and stored offset | 2026-11-15 02:35:42 +02:00 | 2026-11-14 20:58:48 +02:00 |
| Container creation tag, UTC | 2026-11-15 00:38:13 | 2026-11-14 19:01:39 |
| Camera sensitivity and exposure tags | ISO 3200, 10/600 s | ISO 3200, 10/600 s |

Both sources report 3840 × 2160 HEVC 10-bit 4:2:2. The MOV metadata block `MVTG` contains an EXIF directory. Tag IDs checked against tifffile include 0x8827, 0x829A, 0x9003 and 0x9011. The F-number field reads 0/0 and is unusable. These are recording-level tags. They do not prove constant exposure per frame. Keep the recorded offset, container times and provisional observing-night label separate. Do not silently correct the camera clock.

## Visibility and detection

All indices below start at zero. Independent streaming decode yielded regular presentation timestamps and the reported frame totals. To locate candidates, sample the stored luma plane on a four-pixel grid. With at least four samples above code 110, use their median position to search a local window at native resolution. Measure the distance between the bounding box above 110 and the original raster edges. These are **screening settings only**. Low surface brightness, blur, noise and the rings can change the detected extent. A threshold cannot define the visible limb or prove absence.

| Check | Jupiter | Saturn |
|---|---:|---:|
| Original frames | 3,810 | 8,760 |
| Historical PIPP output | 3,003 | 7,209 |
| Historical log, undetected plus partial | 804 + 3 | 1,548 + 3 |
| Detected footprint at least 12 pixels inside, all matched in historical output | 2,987 | 7,179 |
| Positive margin, including near-edge candidates | 3,016 | 7,257 |
| Positive margin but omitted historically | 13 | 48 |
| Minimum historical crop margin for grayscale above 15, pixels | 188 | 183 |

The AVI files contain no original index ledger. A reconstruction matched a central 68 × 68 grayscale patch of each output against nearby decoded luma patches by normalized cross-correlation with integer shifts. Both resulting mappings are strictly increasing. All best scores exceeded 0.9997. One ambiguous final Saturn match required widening the search to indices 7980–8039. Output 7208 matches source 8027 (0.999957 versus 0.995158 for the next candidate). Use the corrected review CSV, not the initial search file. Matching supplies strong correspondence evidence without proving exact historical identities.

No interior dropout appeared under this screen. This includes the lowest observed mean squared horizontal luma differences in central 64 × 64 patches, an exploratory texture check only. The 61 disputed positive-margin frames cluster near entry or exit. For example, Jupiter 646 and Saturn 8002 appear to have the disk or ring tips clear of the boundary on the fixed-scale review plots. Treat these as possible false exclusions. The earlier losses cannot all be ascribed to poor quality. Neither the screening totals nor the historical PIPP totals establish the eligible denominators.

**Controlled check.** A synthetic 16-bit color SER contained 12 fully enclosed disks of radius 30 pixels in 448 × 448 frames. Three peak red codes (18000, 4000, 1600) were crossed with Gaussian blur standard deviations of 0, 5, 14 and 26 pixels. A normalized separable kernel of radius 100 kept the support inside the image. No randomness was used. PIPP returned six frames at automatic threshold 14. Channel sums and maxima matched all four bright cases and only the two least blurred 4000 cases. All four dim cases were missed. Thus detection can depend on blur at fixed position and signal level even with quality estimation off. The constructed cases do not estimate the error rate on real observations.

## Conversion and crop trials

PIPP x64 2.5.9 ran successfully through the desktop. Standalone `pipp_core.exe` help was available, but bounded conversion attempts stalled, including a two-frame request outside the sandbox. The GUI invoked the core without the logged argument list on its process command line. Do not treat the log as a tested standalone command.

Five short MOV sequences were remuxed without re-encoding. Each contained 60 frames. PIPP used its Planetary preset, automatic detection, minimum object size 25 pixels, centering and a zero-offset 448 × 448 crop. Quality estimation and weighting were disabled.

| Source indices | Auto threshold | Accepted | Result |
|---|---:|---:|---|
| Jupiter 630–689 | 8 | 50 | Nine detection failures and one partial. Output matches indices 640–689. |
| Jupiter 1890–1949 | 8 | 60 | Repeat produced identical SER pixel payload. |
| Saturn 780–839 | 12 | 60 | Includes candidates omitted by the historical run. |
| Saturn 4380–4439 | 11 | 60 | Mid-transit check. |
| Saturn 7980–8039 | 10 | 60 | Includes near-edge frames such as 8036 where the threshold footprint meets the image edge. |

Both historical whole-recording logs reported threshold 1. Cutting the same source into excerpts changed the auto threshold and acceptance. Reconcile source indices for the actual processing attempt. Never concatenate separately auto-filtered chunks on the assumption that they reproduce whole-recording detection.

**Direct MOV input lost precision.** All five SER headers reported BGR color, 8 bits per channel. The SER pixel-depth selector in Input Options concerns SER input. At source indices 1920 and 4410 the central matched 64 × 64 regions contained respectively 300 and 588 distinct ten-bit luma codes. Independent RGB48 decoding produced 3,088 and 2,718 distinct green codes there, compared with 92 and 179 in PIPP output. RGB conversion and chroma interpolation can create additional code levels. These counts are diagnostic, not estimates of effective sensor precision. The decisive result is the eight-bit output header and payload size.

**A higher-precision route worked on small samples.** PyAV decoded source indices 1914–1925 and 4404–4415 at native resolution using the indicated limited range and BT.709 matrix to full-range RGB48. A fixed 512 × 512 integer window per short sequence was written as BGR16 SER. PIPP accepted 12/12 for each and emitted 16-bit 448 × 448 SER. After locating the integer translation by the green peak, every sample in each output crop matched its input window exactly (14,450,688 channel samples). This establishes sample preservation in PIPP for these inputs. It does not validate linear-light interpretation, the absolute colors or the full drift. The 512-pixel window is a test fixture only.

The crop has ample room for the visible disk and rings in the centered examples. Historical thresholded footprints support that finding. Near an original edge the nominal crop can extend outside the recorded image. Check padding, the limb and both ring tips at entry and exit. Exclude padding from any background estimate. Enlarging the output cannot recover a clipped target.

## AutoStakkert! evidence and limits

The installed 4.0.11 x64 executable launched. Desktop control could not access its windows reliably. No unattended analysis, alignment point placement or stacking is claimed. Four historical session files and the processing log identify 3,003 Jupiter and 7,209 Saturn inputs. Each session has that many Planet Stabilization rows, 14 or 11 alignment points respectively, Planet stabilization, automatic quality enabled, local quality, Gradient, Noise Robust 4, automatic alignment reference and AP size 24. Minimum brightness was 10 for Jupiter and 5 for Saturn. Frame limits and discard-worst were off. The filenames contain `lapl4`. Do not infer a separate selectable Gradient or Laplace algorithm from those labels.

The [4.0.11 interface illustration, page 24](https://media.afastronomie.fr/RCE/RCE2024/PELLETIER.pdf#page=24) documents automatic quality, noise robustness, local and global selection, four count fields and four percentage fields. [The developer’s explanation](https://groups.io/g/autostakkert/message/1819) distinguishes per-alignment-point ranking from whole-frame ranking. A quality plot alone does not distinguish the modes. The [software guide](https://www.autostakkert.com/wp/guides/) lists SER support.

There is no observed loss between historical AVI counts and stabilization records. Those rows do not identify per-stack contributors. Neither the available session fields, logs nor TIFF tags established exact selected counts, rounding, implicit exclusions after alignment or behavior at 100%. The old series had no 100% stack. These questions remain open.

## Practical procedure and responsibilities

**Current limit.** Review feasibility first. Do not start the twelve-stack series. All numbers for crop size, detector settings, ranking, Noise Robust, AP layout and conversion remain provisional.

### Source review and preparation

1. Keep originals read-only. The evidence directory is `results/feasibility-20261214/` relative to the repository root. The local `pilot.json` contains both approved recordings with unknown eligible counts and empty stack lists. Use a new directory for each repeat.
2. First review the 15 sheets in `blind_review/` against the originals without detector labels. The red line marks the raster edge. Use copies of `DSCF5602_decisions.csv` and `DSCF5574_decisions.csv` in that folder. Record full, partial, absent or unresolved, reviewer and reason before consulting `edge_review/` and the corrected `DSCF5602_review.csv` and `DSCF5574_review.csv` mappings. Judge full visibility of disk and rings before viewing quality scores. Check the first and last visible frames, all gaps and uncertain detections. Include blurred but complete frames. The separate reviewer session originally planned here was cancelled under [D24](DECISION_LOG.md). Keep residual uncertainty as a distinct exclusion reason and audit source coverage independently of PIPP. Do not use the 12-pixel screen as an exclusion rule.
3. **Approved for pilot testing only (D22).** Stream the reviewed ordered frames through a fixed, documented high-precision decoder and feed PIPP color SER. A bounded moving window could reduce disk use if its integer coordinates, padding and source mapping are recorded and verified. This extra step would change the preprocessing procedure. Test it separately before adoption. A single fixed 512-pixel window cannot cover the full drift. If needed, use bounded batches with fixed conversion and validate the reconstructed sequence against the reviewed list. Do not silently substitute the eight-bit route.

### Reproduce the PIPP check

The [SHA-256 inventory](pilot/feasibility-sha256.json) identifies the original MOVs by basename and selected evidence by path relative to the evidence directory. Compare hashes of the retained files before reuse. SER headers can differ on a repeat, so compare decoded samples separately.

To reconstruct the two 512 × 512 inputs, decode in presentation order with PyAV 19.1.0. Convert the full frame to `rgb48le` with ITU709, MPEG source range and JPEG destination range. Use zero-based top-left coordinates (1528, 981) for Jupiter frames 1914–1925 and (1910, 821) for Saturn frames 4404–4415 inclusive. Reverse RGB channel order and write interleaved little-endian BGR16 (SER color ID 101, 12 frames). For each returned frame, subtract the output green maximum location from the input maximum location, taking the first maximum in row-major order. Check that both offsets lie in 0–64 and compare all three channels of the corresponding 448 × 448 input crop against the output.

Use **PIPP 2.5.9**. The two small `DSCF5602_rgb16.ser` and `DSCF5574_rgb16.ser` files in the investigation folder are sufficient to repeat the precision check. These files are untimed excerpts and must never become full pilot inputs.

1. In **Source Files**, choose **Batch Mode**, add the two excerpts and select **Planetary**. In **Input Options**, use SER pixel depth **As SER File Header**, no input dropping, no binning, no frame limit and no monochrome debayering.
2. In **Processing Options**, check **Object/Planetary**, **Enable Object Detection**, minimum size 25, automatic threshold and **Centre Object In Each Frame**. Enable crop 448 × 448 with both offsets zero. Keep gain and gamma at 1. Disable median filtering, monochrome conversion, histogram stretching, overexposure rejection, rotation, flipping and resizing. This reproduces the detector trial only. For final processing, verify the output against the reviewed set. Stop on any missed eligible frame or extra frame.
3. In **Quality Options**, leave **Enable Quality Estimation** and weighting off. Reordering and limiting must be inactive. In **Output Options**, choose SER, no splitting, zero dropped frames and a **new timestamped subdirectory** in the trial workspace. Never write into the original MOV directories.
4. Use **Do Processing → Start Processing**. Retain the output, `logs\pipp_options.pof` and each log. Expect two 12-frame color SER files with 16-bit samples from these controls. I can compare all pixels and check the headers again. Restore any personal preferences after testing. No standalone CLI is required.

### Manual AutoStakkert! checkpoint

Desktop automation reported a running application with no targetable window. The operator completed a small **AutoStakkert! 4.0.11 x64** compatibility test on the two excerpts. The following historical instructions describe the planned checks. See the [actual sequence and results](pilot/MANUAL_CHECKS.md#short-clip-results) before interpreting them. Use a fresh directory per source and attempt such as `results\pilot-checks\DSCF5602\attempt-01/`. Copy only the matching cropped 12-frame SER from `pipp_20261214_091842/` there. Keep the existing outputs intact. A 12-frame control tests loading and counts only. Stop and record any minimum-length constraint.

1. **Open** the SER. Verify color, dimensions, orientation, full target, input count and displayed range. Capture the build, preview, panel and enabled advanced options. Clear any frame limits or manual exclusions. Disable discard-worst, additional rejection, sharpening, normalization, independent channel changes, RGB Align, drizzle and resampling. Disable forwarding to other applications. Save session settings and the processing log before another run.
2. Choose **Planet (COG)**. In **Quality Estimator**, try clearing **Automatic**, set **Noise Robust** to 4 and choose **Global (Frame)** for one ranking shared by all points. Confirm these remain active after **Analyse**. Record the actual selectable labels, effective noise setting and saved quality fields. Stop if the build switches back or differs. Leave the internal alignment reference automatic and record it separately from the study reference.
3. In the frame viewer start with **AP Size** 24 and **Min Bright** 10 for Jupiter or 5 for Saturn. **Place AP grid** once. Inspect point coverage across the disk and resolved rings. Avoid points on empty sky or padding. Save the actual coordinates and layout. Never optimize individual percentages independently.
4. For the manual short count check, request **100** in one **%** field, remaining fields zero, all **#** fields zero. Select uncompressed TIFF, **Save in Folders**, drizzle off. Capture the input, analysed, valid and used counts, any rejected frames and any warnings from **Stack**. Preserve the TIFF, session, screenshots and logs. A separate fresh run with **#** equal to the verified input count and **%** fields zero can check consistency. Pixel agreement alone cannot establish contributor identities. If counts are absent, record them as unknown and escalate the reference question before the full series.
5. For later authorized full runs use one verified intermediate per target. Use **%** groups 5/10/25/100 and 50/75/100, all unused fields zero, and separate fresh output roots. Reuse identical analysis and AP settings. Preserve the second 100% as a reproducibility control. Compare decoded samples, actual counts, settings and file hashes. Resolve discrepancies before registering one reference. Do not overwrite or register a duplicate percentage. Keep nominal percentages, eligible totals, reported selections and effective contributors distinct. Record a row per output with source ID, run folder, mode, nominal percentage, loaded count, valid count, reported selection, actual contributing count if exposed, evidence location and unresolved differences. A display of the requested percentage is insufficient.

### Registration, acceptance and deliverables

- **Eligibility and conversion.** Require a reviewed ledger with no unresolved decisions, one ordered copy of each eligible frame, count reconciliation through both programs and evidence for complete inclusion at 100%. Preserve the processing configuration, source IDs, decoder and software versions, index maps, precision checks and any deviations. Withhold comparative interpretation if these checks fail.
- **Stacks and regions.** After authorization expect six primary unsharpened RGB16 TIFFs per target and separate controls. Add only actual stacks to the working registry using the [worksheet](pilot/RECORDING.md). Use null and a reason for unreported selected counts. Run `afs validate --registry pilot.json --all` from the registry directory with the installed launcher on PATH. Open `afs-gui pilot.json` for linked previews. Header validation alone cannot prove decoding. Check scale, alignment, clipping, padding and comparable features on every variant before viewing values. Save detail and uniform illuminated noise rectangles, normally on the 100% basis. Check sky usability separately. Confirm overlays manually and revalidate. Regenerate inconsistent sets first.
- **Scientific checks.** The current application exposes red-channel diagnostics only. A complete diagnostic run with no Pareto criteria is expected. Review trial metric definitions before implementing and testing sharpness, local contrast, on-object noise, optional sky and relative color under the [controlled perturbation plan](PILOT_READINESS.md). Test cross-sensitivity and real-region suitability. Preserve unavailable values and reasons. A pilot may reveal that a candidate or configuration is unsuitable.
- **Analysis and reports.** For each authorized candidate configuration retain the registry snapshot, input hashes, version and lock, resolved settings, seeds, run ID, log, JSON, six CSV tables and PNG/PDF pairs. Check absolute values and signed differences against the same recording’s 100%. Verify non-dominance independently over all 15 pairs of six settings only when both sharpness and on-object noise are available throughout. Report excluded fronts. One recording per target cannot establish repeatability. Keep pilot and main results separate. Record runtime, peak memory, responsiveness and cancellation evidence. No preferred percentage is an acceptance condition.

## Local evidence index

The local `sha256.json` records both original MOV digests and the investigation files available at hashing. The ignored investigation folder contains `scan.py`, per-frame luma CSVs, `match.py`, `endcheck.py`, `audit.py`, corrected review ledgers, `edges.py`, 15 labeled and 15 blinded boundary sheets covering 230 distinct indices, `metadata.py`, `clips.py`, `compare.py`, `control.py`, `rgbtest.py` and `precision.py`. The trials used temporary Python 3.12 environments with PyAV 19.1.0, NumPy and OpenCV for matching. No application dependency changed. These local analysis aids use fixed filenames. Use a fresh directory for repeats.

| Local subdirectory | Evidence |
|---|---|
| `pipp_20261214_090839` | First Jupiter middle probe |
| `pipp_20261214_091031` | Five MOV probes including repeat |
| `pipp_20261214_091256` | Fully contained synthetic disk control |
| `pipp_20261214_091842` | Both 16-bit cropped outputs, checked in `precision.csv` |

The [M11 record](WINDOWS_RELEASE.md) identifies the diagnostic software. Its release verification and these technical checks supply no validation of scientific metrics.
