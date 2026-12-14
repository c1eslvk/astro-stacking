# Pilot intake and historical processing · 14 December 2026

**Updated after author clarification.** Jupiter DSCF5602 and Saturn DSCF5574 are reserved for this pilot. The author approved feasibility tests only at this stage. See the [technical findings and operator procedure](PILOT_FEASIBILITY.md).

## Source inventory

The November thesis folders contain 13 nonempty MOVs. The camera comment identifies a Fujifilm X-T5. All 13 video tracks report 3840 × 2160 HEVC, 10-bit 4:2:2 (`yuv422p10le`). The table uses folder labels, stream frame counts, average frame rates and durations rounded to 0.1 s. The rates shown as 59.94 and 29.97 are 60000/1001 and 30000/1001 frames/s respectively. These are header observations. Complete independent decoding was verified only for DSCF5602 and DSCF5574.

| Target and folder date | MOV stem | Frames | Frames/s | Duration (s) |
|---|---|---:|---:|---:|
| Jupiter · 15 Nov 2026 | DSCF5600 | 60 | 59.94 | 1.0 |
| Jupiter | DSCF5601 | 5,820 | 59.94 | 97.1 |
| Jupiter | DSCF5602 | 3,810 | 29.97 | 127.1 |
| Jupiter | DSCF5603 | 3,480 | 29.97 | 116.1 |
| Saturn · 14 Nov 2026 | DSCF5572 | 6,720 | 59.94 | 112.1 |
| Saturn | DSCF5573 | 8,460 | 59.94 | 141.1 |
| Saturn | DSCF5574 | 8,760 | 59.94 | 146.1 |
| Saturn | DSCF5575 | 7,860 | 59.94 | 131.1 |
| Saturn | DSCF5576 | 8,220 | 59.94 | 137.1 |
| Saturn | DSCF5577 | 7,860 | 59.94 | 131.1 |
| Saturn | DSCF5597 | 5,820 | 59.94 | 97.1 |
| Saturn | DSCF5598 | 6,480 | 59.94 | 108.1 |
| Saturn | DSCF5599 | 5,880 | 59.94 | 98.1 |

The separate thesis-video directory contains an empty namesake of DSCF5572. Exclude it. The current lunar directory is empty. Exclude the earlier lunar recording entirely because it used a different camera. New lunar acquisition is a separate future decision.

The November recordings use unmotorized drift capture. The folder date changes at midnight. The working registry uses one provisional observing-night label. Preserve camera timestamps separately from container creation times. See [acquisition evidence](PILOT_FEASIBILITY.md#acquisition).

## Installed tools and earlier processing

| Tool | Local evidence |
|---|---|
| PIPP 2.5.9 | Installed `pipp_core.exe` and `pipp_dll.dll` contain the same v2.5.9 identifier as both November processing logs. The GUI wrapper's Windows file version is 1.0.0.0. |
| AutoStakkert! 4.0.11 x64 | Installed executable file version 4.0.11.0 and saved `.as3` session version 4.0.11 agree. |

| Earlier source | PIPP input | No planet detected | Partial planet | AVI and AutoStakkert! input | Existing TIFF percentages |
|---|---:|---:|---:|---:|---|
| DSCF5602 | 3,810 | 804 | 3 | 3,003 | 25, 50, 75 |
| DSCF5574 | 8,760 | 1,548 | 3 | 7,209 | 50 |

The earlier `pipp_options.pof` files enabled planet checking, centering and a 448 × 448 crop. Both logs show detection-based discards despite quality estimation being disabled. Detection failure alone cannot distinguish a missing target from a detector error. The earlier frame counts need an independent eligibility audit under revised D04. Neither stack set includes a 100% reference.

Read-only spot checks decoded frames near 0%, 25%, 50%, 75% and 99% of each November track. These are temporal positions, unrelated to the retained percentages. In DSCF5602, maximum stored ten-bit luma codes were 88, 364, 363, 377 and 92. In DSCF5574 they were 81, 665, 671, 668 and 85. The low endpoint maxima warrant checking whether the target leaves the field. Five samples cannot establish continuous coverage, identify all rejected frames or justify trimming.

Both AVI streams decode as uncompressed `bgr24` at 448 × 448, with eight bits per channel. All four earlier TIFFs decoded as single-image uncompressed 448 × 448 RGB with unsigned 16-bit samples. The TIFF format cannot establish preservation of the original ten-bit video signal through the AVI stage.

## Status after intake

Earlier outputs remain historical evidence only. Keep the approved pilot material separate from all main-study recordings. The [current procedure](PILOT_FEASIBILITY.md) supersedes the original proposal to retain every frame. Technical exclusion is required for absent or partial targets. Quality selection belongs in AutoStakkert!.
