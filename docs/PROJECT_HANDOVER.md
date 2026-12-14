# Project handover · 14 December 2026

Resume at **planetary pilot feasibility review**. Full stack generation awaits author approval. No pilot or main-study comparisons are available. Start with the [feasibility report](PILOT_FEASIBILITY.md), [decisions D04 and D19–D21](DECISION_LOG.md) and [open questions](OPEN_QUESTIONS.md).

## Software checkpoint

The author approved M11 on 13 December. Commit `1b0f7b9` contains the corrected release builder and verification record. The [Windows source release](WINDOWS_RELEASE.md) packages application revision `0a2c226`. Use that revision to reproduce the recorded ZIP.

The 14 December recheck reproduced the archive byte for byte. All 288 checkout tests and 283 packaged tests passed. The checkout includes five builder tests. Fresh Windows installations verified CLI execution without Qt, native desktop launch, reopening a CLI run and agreement across six synthetic result tables from a separate working directory. These tests establish software behavior only. Scientific metrics still require definition, implementation and evaluation.

## Evidence and next actions

1. Locate the read-only originals and the local `results/feasibility-20261214/` directory. Check the [selected digests](pilot/feasibility-sha256.json) before reuse. A clone alone lacks the media, working registry, review sheets and tool outputs. Recover those separately or recreate the evidence in a new directory. Preserve earlier attempts.
2. Review the proposed conversion with the author. Direct MOV trials produced eight-bit output. The 16-bit excerpts preserved all tested samples through cropping. Full-transit conversion and centering still need verification.
3. Use copies of the blinded worksheets for 90 Jupiter and 140 Saturn boundary frames. Reconcile all gaps and uncertain detections against the originals. Keep fully visible blurred frames, including the complete rings for Saturn. Neither historical PIPP counts nor automatic screening totals define eligibility.
4. After authorization, follow the [operator procedure](PILOT_FEASIBILITY.md) for a manual AutoStakkert! 4.0.11 check on each 12-frame excerpt. Record actual ranking and contributor evidence. Stop if full inclusion cannot be verified. No detector threshold, alignment layout or conversion route is final.
5. Obtain approval before generating the twelve primary stacks and separate reference controls. Follow the [readiness checklist](PILOT_READINESS.md). Keep both pilot recordings outside the main study and exclude the older lunar material.

The [registry template](pilot/registry.template.json) is empty. With the local evidence present, run the following from the repository root after locked installation.

```powershell
.\.venv\Scripts\afs.exe validate --registry results/feasibility-20261214/pilot.json --all
```

At handover the working registry has two recordings, twelve missing variants and two missing ROI reviews. These fourteen findings are expected at this stage. Recheck them when adding actual data. Preserve any separate local thesis edits during subsequent work.
