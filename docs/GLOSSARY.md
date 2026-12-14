# Glossary

## Astronomy and processing

| Term | Definition |
| --- | --- |
| Seeing | Apparent image motion and blur caused by atmospheric turbulence. |
| Observing session | A group of recordings acquired during the same observation period. Recordings in one session can share weather, seeing, or setup effects. |
| Recording | A source video and its associated metadata, derived stacks, and shared ROI. |
| Frame | An individual image in a recording. |
| Technical eligibility | Full target visibility in the original frame, including Saturn’s rings. Resolve doubtful detections from source evidence before quality selection. |
| Frame ranking | Ordering frames by a quality score produced by the selected external workflow. |
| Retained percentage | The nominal fraction of the eligible frame pool selected for one stack, expressed as a percentage. |
| PIPP | Planetary Imaging PreProcessor, the external tool used to prepare video recordings. |
| AutoStakkert! | External software used for frame assessment, selection, alignment, and stacking in this study. |
| Alignment point | An image location used by stacking software to register local regions across frames. |
| Image registration | Matching image coordinates so corresponding features occupy equivalent positions. Subpixel registration can require resampling. |
| Interpolation | Estimation of sample values on a changed pixel grid, which may affect detail and noise. |
| Stack | An image formed by combining selected, aligned frames. |
| Reference stack | The stack using all technically eligible frames from the same recording, used for within-recording changes and normally for selecting ROI. |
| Limb | Apparent edge of a celestial body's disk. |
| Clipping | Truncation of recorded values at a minimum or maximum, removing variation beyond that limit. |
| TIFF | Tagged Image File Format. The project requires color .tif and .tiff input with preservation of 16-bit samples per channel. |
| RGB | Red, green, and blue channels. Three unsigned 16-bit channels represent one pixel in the example TIFF. |
| MOV | QuickTime movie container used for the source recordings. |
| FPS | Frames per second. |
| ISO | International Organization for Standardization. In this context the camera's ISO exposure-index setting is recorded as acquisition metadata. |

## Measurements and statistics

| Term | Definition |
| --- | --- |
| ROI | Region of interest. A saved subset of image pixels used for a particular measurement purpose. |
| Sharpness | Strength or definition of spatial detail at the scale represented by a specified metric. |
| Laplacian | A second-order spatial differential operator. The variance of its response is a candidate sharpness measure. |
| Gradient magnitude | Strength of the first-order spatial change in image intensity. |
| Local contrast | Variation in intensity relative to the surrounding area at a chosen spatial scale. |
| Residual noise estimate | An estimate of random-looking variation in a processed stack. Fine structure and artifacts can contribute to the estimate. |
| MAD | Median absolute deviation, the median of absolute deviations from a sample median. |
| Relative color stability | Consistency of a defined color measurement relative to the 100% stack under the same processing settings. |
| Paired comparison | A comparison of outcomes linked by a common source, here stacks derived from the same recording. |
| Central tendency and dispersion | A summary of typical values and a summary of their spread, respectively. |
| Pseudoreplication | Treating dependent measurements as independent replicates. |
| Pareto dominance | A variant is at least as favorable as another on all selected objectives and better on at least one. |
| Pareto front | The non-dominated variants among the alternatives evaluated. |

## Software and exports

| Term | Definition |
| --- | --- |
| CLI and GUI | Command-line interface and graphical user interface, respectively. |
| Batch analysis | Processing multiple recording sets using one invocation and configuration. |
| Experiment registry | Structured record connecting sessions, recordings, stacks, configurations, and their status. |
| JSON and YAML | JavaScript Object Notation and YAML Ain't Markup Language, candidate structured text formats for the registry. JSON is also the required run-record export. |
| CSV | Comma-separated values, the tabular export format for results and statuses. |
| PNG and PDF | Portable Network Graphics for raster figures, and Portable Document Format for vector thesis plots. |
| XLSX and SVG | Excel workbook format based on Office Open XML, and Scalable Vector Graphics. Both are optional export formats. |
| CPU, GPU and RAM | Central processing unit, graphics processing unit, and random-access memory. The initial analysis runs on the CPU. |
