# Two manual pilot checks · 14 December 2026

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

5. Add your initials in `reviewer` and a brief geometric reason in `rationale`. Leave `second_review` and `adjudication` blank for independent checking. Never guess or discard an uncertain frame. Save as comma-separated UTF-8 CSV in the working locations above. Reopen to check seven columns and 90 or 140 data rows.
6. Send Codex both saved paths, your review date, any difficult index ranges and any missing sheets. Codex can count decisions and identify conflicts. Retain the first pass unchanged for a separate blinded check and original-frame reconciliation.

## 2. Test AutoStakkert! with two short color samples

Use **AutoStakkert! 4.0.11 x64**. Perform one independent 100% compatibility trial per row. Each working folder already contains its input and a blank `notes.txt`. Save all new evidence inside that same folder. Use Windows + Shift + S for screenshots and save them with the names below. Use a new numbered folder for any retry.

| Working folder | Open this file | Trial Min Bright |
|---|---|---|
| `results/pilot-checks/DSCF5602/attempt-01/` | `DSCF5602_rgb16_pipp.ser` | 10 |
| `results/pilot-checks/DSCF5574/attempt-01/` | `DSCF5574_rgb16_pipp.ser` | 5 |

The source copies are in `results/feasibility-20261214/pipp_20261214_091842/`. Use the **448 × 448** PIPP outputs above. Leave the 512 × 512 inputs and earlier eight-bit trials alone.

1. Click **Open** and select one SER. Expect 12 color frames, 16 bits per channel in the file. Check the first and last previews, orientation, full disk and rings. Save `01-input.png` showing the controls and count. If the count differs from 12 or the preview is clipped or monochrome, save the evidence and stop that trial. Record any reported depth in `notes.txt`. A preview alone cannot prove precision.
2. Select **Planet (COG)** and automatic internal alignment reference. Under **Quality Estimator**, try clearing **Automatic**, choosing **Global (Frame)** and **Noise Robust 4**. Clear frame limits, manual exclusions, discard-worst and additional rejection. Disable normalization, sharpening, independent channel changes, RGB Align, drizzle, resampling and external forwarding. Keep color. Record the actual labels and any unavailable controls.
3. Click **Analyse**. Save `02-analysis.png` showing the effective settings and counts. Check that global ranking and the noise setting persisted. If the build refuses the clip, changes the ranking, drops frames or cannot apply the trial settings, capture the message and stop that trial. Never pad, duplicate frames or substitute another ranking.
4. In the frame viewer set **AP Size 24** and the **Min Bright** value above. Click **Place AP grid** once. Check coverage of the disk and resolved rings. Stop if points fall on padding or empty sky or coverage fails. Save `03-grid.png` and preserve the layout in the session if supported.
5. Set **one % field to 100**. Set every other % field and all **#** fields to zero. Select uncompressed TIFF, **Save in Folders**, original scale and no sharpened copy. Confirm the destination is inside this attempt. Click **Stack** once. Save `04-result.png` or `error.png` if blocked. Preserve the generated TIFF and subfolder names, session (`.as3` if available) and processing log. Save or copy the log before opening another sample.
6. Complete `notes.txt` before restarting for the other target. Record input, analysed, valid, rejected, selected and actual contributing counts separately. Give the screenshot or log supporting each. Write **unknown** for anything hidden. Include the build, effective settings, warnings, stopping point and any files saved elsewhere.

**Interpretation.** A readable unsharpened color TIFF with the intended settings and no unexplained loss supports short-clip compatibility. Codex should check its actual dimensions, channels and depth. The expected all-frame count is 12. A request for 100% or even matching counts cannot prove identities. If counts are hidden, inclusion remains unresolved. A minimum-length error is useful evidence. Report it without retrying larger inputs. Twelve frames cannot establish rounding, ranking stability or behavior across the pilot percentages. Do not test 5–75% or register these controls as pilot stacks.

**Return to Codex** with both attempt paths, saved notes, any errors and any missing evidence. If using the same workspace, paths suffice. Keep the original recordings local.
