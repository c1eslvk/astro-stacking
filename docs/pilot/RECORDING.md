# Pilot recording worksheet

Use one working copy per actual MOV outside Git. Keep the [registry](registry.template.json) authoritative for identifiers, counts, paths, settings and regions. Link the worksheet and supporting logs from recording metadata. Empty cells mean pending review. Explain unavailable information and preserve failed attempts.

## Intake

Insert the following session into the appropriate object's `sessions` list, replacing both placeholder IDs before use. If the session is already present, append only the recording to its list. Populate known fields from the source and logs. Preserve unknowns as `null` and add a nonblank explanation by field name in `missing_reasons`. Record capture time with its time zone and use seconds for exposure. Use consistent identifiers across the MOV, processing logs and exports.

```json
{
  "session_id": "<session-id>",
  "recordings": [{
    "recording_id": "<recording-id>",
    "dataset_role": "pilot",
    "metadata": {
      "source_mov": null,
      "capture_time": null,
      "equipment": null,
      "optics": null,
      "iso": null,
      "exposure_seconds": null,
      "fps": null,
      "original_frame_count": null,
      "observing_conditions": null,
      "pipp_version": null,
      "pipp_settings": null,
      "pipp_input_count": null,
      "pipp_output": null,
      "pipp_output_count": null,
      "autostakkert_version": null,
      "autostakkert_settings": null,
      "eligible_frame_pool": null,
      "review_notes": null,
      "deviations": null,
      "missing_reasons": {}
    },
    "stacks": []
  }]
}
```

## Processing evidence

| Check | Observation or evidence path |
|---|---|
| Object / session / recording, operator, date and pilot-only designation | |
| Capture mode, focus, tracking, seeing, clipping and changes from plan | |
| Original vs decoded count, absent, partial, unresolved and fully visible counts, source map, conversion precision, crop and disabled quality filters | |
| AutoStakkert! input vs PIPP output, exclusions and evidence for the eligible pool | |
| Fixed ranking, quality, alignment points, crop, output scale, color processing and sharpening disabled | |
| Evidence for what 100% includes, reported counts and discrepancies | |
| TIFF channel encoding, intensity interpretation and unresolved settings | |

Append an entry to `stacks` only for an actual output. Replace the ID and path in this 100% example. Use the actual nominal percentage for each variant. When a selected count is known, enter the integer and remove `missing_reason`. Otherwise supply the real reason. Relative paths start at the registry directory.

```json
{
  "stack_id": "<stack-id>",
  "retained_percent": 100,
  "path": "<relative-path>.tif",
  "selected_frame_count": null,
  "missing_reason": "<why the count is unavailable>",
  "metadata": {"processing_log": null}
}
```

Attach the reviewed source-frame ledger. Record each disputed index, original-field evidence, decision, reviewer and reason. Confirm all eligible frames survived in order. Record any difference between eligible, loaded, selected and contributing counts. An unknown count remains null.

## Inspect before comparing outcomes

Check each variant against the same basis. Record actual dimensions, TIFF inspection and decoding separately. Inspect overlays at common magnification and gain. Use the GUI to save rectangles, basis and review evidence in the registry.

| Nominal | Stack ID or missing reason | Width × height, header and decode | Position, scale, detail and noise coverage | Clipping, artifacts, action or exclusion |
|---|---|---|---|---|
| 5% | | | | |
| 10% | | | | |
| 25% | | | | |
| 50% | | | | |
| 75% | | | | |
| 100% | | | | |

| Review item | Evidence or decision |
|---|---|
| Basis ID and rationale if different from 100%, operator and review date | |
| Detail region IDs, boundary risks, uniform illuminated patches and residual texture | |
| Available sky, black clipping, comparable illuminated color area and rejected regions | |
| Regeneration attempts, changed inputs, renewed review and remaining restrictions | |
| Diagnostic run ID, saved registry snapshot, findings and decode failures | |
| Candidate run IDs and configuration references when authorized | |

If a stack is missing or unusable, follow the [incomplete-set rules](../EXPERIMENT_PROTOCOL.md#incomplete-sets-and-exclusions). Retain prior logs and identify superseded sets. Never mix variants from incompatible processing attempts.
