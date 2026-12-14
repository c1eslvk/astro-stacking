# Two manual pilot checks · 14 December 2026

**Completed.** These instructions document the procedures. Resume at the [handover](../PROJECT_HANDOVER.md). Preserve the completed worksheets and attempts unchanged.

In File Explorer, open the project folder containing `PROJECT_STATUS.md` and `results`. Every path below is relative to that folder. The working copies are ready under `results/pilot-checks/`. Keep the original evidence under `results/feasibility-20261214/` unchanged. No PIPP run or full pilot series is needed.

## 1. Review visibility at the frame boundary

Open `results/feasibility-20261214/blind_review/` in File Explorer. Open the PNGs in a viewer with zoom. Open the **working CSVs** below in a spreadsheet using UTF-8 and comma separation. Keep the header and original row order.

| Target | Working file to edit | Original frame indices, inclusive | Sheets |
|---|---|---|---|
| Jupiter | `results/pilot-checks/DSCF5602/DSCF5602_decisions.csv` | 615–660 and 3636–3679 | 6 sheets, 90 rows |
| Saturn | `results/pilot-checks/DSCF5574/DSCF5574_decisions.csv` | 759–818 and 7980–8059 | 9 sheets, 140 rows |

1. Keep `edge_review/`, processing logs, detector results and `*_review.csv` closed until the review is saved. The worksheets contain extra frames around disputed transitions. Review every row.
2. Open the exact PNG named in the `sheet` column. Match `source_zero_based` to the number printed over a tile. The first Jupiter row is 3636. Do not assume chronological order or renumber frames.
3. Zoom in. The red line marks the original image boundary, at the bottom during entry and the top during exit. The other edges are limits of a small preview. A target cut off by a preview edge alone needs clarification. Ignore empty unused tiles.
4. Enter **one** of these lowercase values in `visibility`. Judge only whether the whole target was inside the original frame. Do not score sharpness, noise, brightness or appearance.

| Value | Decision | Example rationale |
|---|---|---|
| `full` | Eligible. The whole disk and, for Saturn, both ring tips are visibly inside. Include blurred but complete targets. | Both tips clear of boundary |
| `partial` | Ineligible. Some of the target is visibly cut off at the original boundary. | Upper limb cut off |
| `absent` | Ineligible. The target is clearly outside the original field. | Target has exited |
| `uncertain` | Pending. A faint edge, possible contact, empty crop or incomplete preview prevents a confident decision. | Right ring tip unclear |

5. Add your initials in `reviewer` and a brief geometric reason in `rationale`. Leave `second_review` and `adjudication` blank under D24. Never guess or discard an uncertain frame. Save as comma-separated UTF-8 CSV in the working locations above. Reopen to check seven columns and 90 or 140 data rows.
6. Send Codex both saved paths, your review date, any difficult index ranges and any missing sheets. Codex can count decisions and identify conflicts. Retain the first pass unchanged for traceability and original-frame reconciliation.

### One-time boundary follow-up (D23)

On 14 December 2026 MC completed all 230 first-pass rows. Both files passed structural checks. MC reported recording isolated ambiguous cases near transitions as `full`. Their exact identities are unknown. Preserve the first-pass CSVs. The follow-up covers Jupiter 635–640 and 3657–3662 and Saturn 765–770 and 8040–8045 inclusive. These are review windows, not 24 known ambiguities.

Open only `review.html` and `decisions.csv` in `results/pilot-checks/boundary-24/`. Match B01–B24 by code. Apply the four categories above once per image. Record visibility, initials and a short geometric reason. Use `uncertain` when containment cannot be established. Save in place as UTF-8 comma-separated CSV and report the date. Stop after this pass.

The local HTML displays 258 × 220 pixel windows from the blinded PNGs at 2× with source labels hidden. The list in the order of the four ranges above, ascending within each range, was shuffled using Python `random.Random(20261214).shuffle`. Keep `key.csv` closed during review. It maps codes to zero-based indices and top-left sheet coordinates. `inputs.sha256` records repository-relative input, key and viewer hashes.

Keep both passes separately. D24 supersedes the earlier plan for a separate blinded session. No further author rounds or sensitivity runs are scheduled.

### Author follow-up record · 14 December 2026

MC completed 24/24 rows. The raw `decisions.csv` SHA-256 is `9f64f6b21057036959778c84b57e21b03e3d6efaca7b378885ecc5a665cc2a8a`. In `boundary-24/comparison-20261214.csv` only, B22 and B23 map from `unucertain` to `uncertain` as spelling corrections consistent with both reasons. The raw entries remain unchanged. Jupiter had 2 full, 2 partial and 8 uncertain. Saturn had 5 full, 2 partial and 5 uncertain. All 11 definite decisions matched the first pass. Of 13 uncertain cases, 5 were previously full and 8 partial. These targeted observations cannot estimate uncertainty across either recording.

### Pilot boundary decisions (D24)

The author cancelled the independent session. The prepared ZIP remains unused. Both passes are from one reviewer. Keep the two original worksheets and the follow-up unchanged. Join by recording and zero-based source index using the code key and normalized follow-up. For the 24 reassessed rows use the follow-up, otherwise use the first pass. Only confirmed full targets qualify. Preserve uncertainty separately from visible clipping.

The derived file `results/pilot-checks/boundary-D24-20261214.csv` covers the 230 reviewed indices only. Jupiter has 43 included, 39 partial and 8 uncertain. Saturn has 113 included, 22 partial and 5 uncertain. Both exclusion categories stay outside the primary pool. Five initially full frames are now excluded. Verify the complete recordings against source indices independently of PIPP before finalizing either full pool.

## 2. Test AutoStakkert! with two short color samples

Use **AutoStakkert! 4.0.11 x64**. Perform one independent 100% compatibility trial per row. Each working folder already contains its input and a blank `notes.txt`. Save all new evidence inside that same folder. Use Windows + Shift + S for screenshots and save them with the names below. Use a new numbered folder for any retry.

| Working folder | Open this file | Trial Min Bright |
|---|---|---|
| `results/pilot-checks/DSCF5602/attempt-01/` | `DSCF5602_rgb16_pipp.ser` | 10 |
| `results/pilot-checks/DSCF5574/attempt-01/` | `DSCF5574_rgb16_pipp.ser` | 5 |

The source copies are in `results/feasibility-20261214/pipp_20261214_091842/`. Use the **448 × 448** PIPP outputs above. Leave the 512 × 512 inputs and earlier eight-bit trials alone.

1. Click **Open** and select one SER. Expect 12 color frames, 16 bits per channel in the file. Check the first and last previews, orientation, full disk and rings. Save `01-input.png` showing the controls and count. If the count differs from 12 or the preview is clipped or monochrome, save the evidence and stop that trial. Record any reported depth in `notes.txt`. A preview alone cannot prove precision.
2. Select **Planet (COG)** and automatic internal alignment reference. Under **Quality Estimator**, try clearing **Automatic**, choosing **Global (Frame)** and **Noise Robust 4**. Clear frame limits, manual exclusions, discard-worst and additional rejection. Disable normalization, sharpening, independent channel changes, RGB Align, drizzle, resampling and external forwarding. Keep color. Record the actual labels and any unavailable controls.
3. In the frame viewer set **AP Size 24** and the **Min Bright** value above. Click **Place AP grid** once. Check coverage of the disk and resolved rings. Stop if points fall on padding or empty sky or coverage fails. Save `02-grid.png` and preserve the layout in the session if supported.
4. Click **Analyse**. Save `03-analysis.png` showing the effective settings and counts. Check that global ranking and the noise setting persisted. If the build refuses the clip, changes the ranking, drops frames or cannot apply the trial settings, capture the message and stop that trial. Never pad, duplicate frames or substitute another ranking.
5. Set **one % field to 100**. Set every other % field and all **#** fields to zero. Select uncompressed TIFF, **Save in Folders**, original scale and no sharpened copy. Confirm the destination is inside this attempt. Click **Stack** once. Save `04-result.png` or `error.png` if blocked. Preserve the generated TIFF and subfolder names, session (`.as3` if available) and processing log. Save or copy the log before opening another sample.
6. Complete `notes.txt` before restarting for the other target. Record input, analysed, valid, rejected, selected and actual contributing counts separately. Give the screenshot or log supporting each. Write **unknown** for anything hidden. Include the build, effective settings, warnings, stopping point and any files saved elsewhere.

**Interpretation.** A readable unsharpened color TIFF with the intended settings and no unexplained loss supports short-clip compatibility. Codex should check its actual dimensions, channels and depth. The expected all-frame count is 12. A request for 100% or even matching counts cannot prove identities. If counts are hidden, inclusion remains unresolved. A minimum-length error is useful evidence. Report it without retrying larger inputs. Twelve frames cannot establish rounding, ranking stability or behavior across the pilot percentages. Do not test 5–75% or register these controls as pilot stacks.

**Return to Codex** with both attempt paths, saved notes, any errors and any missing evidence. If using the same workspace, paths suffice. Keep the original recordings local.

## Short clip results

On 14 December 2026 both 12-frame SER trials completed in AutoStakkert! 4.0.11 x64. Each yielded one readable uncompressed 448 × 448 RGB uint16 TIFF and a matching session under `results/pilot-checks/<recording>/attempt-01/AS_P100/`. Per-attempt notes contain hashes and pixel checks. These are compatibility controls outside the registry.

| Recording | Saved APs | Min Bright | Evidence |
|---|---:|---:|---|
| Jupiter DSCF5602 | 14 × 24 px | 10 | Analyse repeated after grid placement. Session confirms AP sizes despite viewer setting 64. No final screenshot. |
| Saturn DSCF5574 | 12 × 24 px | 5 | Grid before Analyse. All stages complete in 04-result.png. Both ring ends present. Zero samples confined to the first image row. |

Both sessions used global ranking, Noise Robust 4, automatic reference and 100% requested. Column Noise Correction was enabled in both. Its effect remains unknown. Each session contains 12 scored stabilization records. Neither establishes the actual contributing count or identities. No separate processing logs were found. Both sessions disabled normalization, sharpening, RGB alignment, drizzle, resampling and external forwarding. Saturn had 226 pixels with at least one zero channel, all in row zero, including 221 fully black pixels. Avoid that row in any sky assessment of this control. Full-recording verification remains pending.
