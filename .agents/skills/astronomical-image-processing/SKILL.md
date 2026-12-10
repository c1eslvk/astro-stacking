---
name: astronomical-image-processing
description: Use when preparing astronomical frames, aligning or stacking them, or tracing artifacts to an image processing step.
---

# Astronomical Image Processing

- Inspect image format, bit depth, data type, intensity scaling, units, and relevant metadata. Check that conversions preserve scientific pixel values and masks. Keep display transforms separate from analysis data.
- For the approved preprocessing, alignment, and stacking workflow, verify assumptions about frame compatibility, coordinate conventions, overlap, and invalid pixels. Inspect aligned frames before attributing defects to stacking.
- Compare intermediate images to locate where artifacts first appear. Check for clipping, quantization, misregistration, and edge effects. Flag proposed processing changes for approval.
