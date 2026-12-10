# References

Status refers to verification of the bibliographic record and the cited point. Applicability to the study's final methods still depends on the pilot and literature review.

## Sharpness, contrast, and noise

- **Verified.** Said Pertuz, Domenec Puig, and Miguel Angel Garcia (2013). *Analysis of focus measure operators for shape-from-focus*. Pattern Recognition 46(5), 1415–1432. DOI 10.1016/j.patcog.2012.11.011. Compares operators based on gradients and the Laplacian under conditions including noise. Supports comparing sharpness candidates and checking cross-sensitivity. The paper studies shape-from-focus, so its relative operator performance should not be assumed for astronomical stacks. [Bibliographic record](https://researchportal.tuni.fi/en/publications/analysis-of-focus-measure-operators-for-shape-from-focus/) · [Article](https://doi.org/10.1016/j.patcog.2012.11.011)
- **Verified.** Eli Peli (1990). *Contrast in complex images*. Journal of the Optical Society of America A 7(10), 2032–2040. DOI 10.1364/JOSAA.7.002032. Supports choosing a local contrast measure with a defined spatial scale. Peli's band-limited measure differs from the local standard-deviation-to-mean candidate proposed for the pilot. [Publisher](https://opg.optica.org/josaa/abstract.cfm?uri=josaa-7-10-2032) · [Article](https://doi.org/10.1364/JOSAA.7.002032)
- **Verified.** David L. Donoho and Iain M. Johnstone (1994). *Ideal spatial adaptation by wavelet shrinkage*. Biometrika 81(3), 425–455. DOI 10.1093/biomet/81.3.425. The scikit-image documentation cites this work for the median absolute deviation of wavelet detail coefficients. It provides background for the noise-estimator candidate. It does not validate the candidate against correlated residual noise or astronomical texture. [Publisher issue record](https://academic.oup.com/biomet/issue/81/3?browseBy=volume) · [Article](https://doi.org/10.1093/biomet/81.3.425)
- **Verified technical source.** scikit-image contributors. *scikit-image 0.23.2 API reference — restoration.estimate_sigma*. Documents a robust wavelet-based estimator for Gaussian noise. This identifies a candidate, without selecting a dependency or extending its assumptions to the final data. [API reference](https://scikit-image.org/docs/0.23.x/api/skimage.restoration.html#skimage.restoration.estimate_sigma)

## Descriptive and hierarchical analysis

- **Verified.** Stanley E. Lazic (2010). *The problem of pseudoreplication in neuroscientific studies: is it affecting your analysis?* BMC Neuroscience 11, article 5. DOI 10.1186/1471-2202-11-5. Explains why repeated and nested observations should be analyzed with their dependence preserved. The relevance here is the relationship among stacks, recordings, and sessions. [PubMed record](https://pubmed.ncbi.nlm.nih.gov/20074371/?dopt=Abstract) · [Article](https://doi.org/10.1186/1471-2202-11-5)
- **Verified.** Johannes Oberpriller, Melina de Souza Leite, and Maximilian Pichler (2022). *Fixed or random? On the reliability of mixed-effects models for a small number of levels in grouping variables*. Ecology and Evolution 12(7), e9062. DOI 10.1002/ece3.9062. Provides context about inference and variance estimation with few grouping levels. Informs discussion of optional formal tests and does not determine the final model. [Publisher](https://doi.org/10.1002/ece3.9062)

## Pareto analysis

- **Verified.** Stephen Boyd and Lieven Vandenberghe (2004). *Convex Optimization*. Cambridge University Press. Sections 4.7.3 and 4.7.5 describe Pareto optimality, dominance, and trade-offs. These definitions support identifying non-dominated variants in the finite set of tested percentages. [Book site](https://web.stanford.edu/~boyd/cvxbook/) · [Relevant section](https://stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf#page=196)

## Software and data sources

- **Verified project site.** Emil Kraaikamp, *AutoStakkert!*. Source for software identity. Verify the instructions and behavior of the installed version, including retained counts and settings, before relying on them in the thesis. [Project site](https://www.autostakkert.com/wp/)
- **Verified technical source.** The Qt Company, *Qt for Python*. Identifies PySide6 as the Qt Python binding. It supports the toolkit evaluation and does not establish a project dependency. [Qt for Python documentation](https://doc.qt.io/qtforpython-6/)
- **Project observation.** The example Saturn file DSCF5574_pipp_lapl4_ap11.tif was inspected during requirements analysis. TIFF tags reported 448 × 448 pixels, RGB, no compression, and three unsigned 16-bit samples per pixel. The author identified it as unprocessed after stacking. This supports the initial TIFF requirement without assuming the remaining datasets have the same dimensions.

## Sources requiring verification or selection

- **PIPP.** Identify the installed release and an authoritative version-specific reference. Confirm the conversion, centering, cropping, and frame-pool behavior from actual settings and logs.
- **AutoStakkert! version-specific behavior.** Confirm selection counts, ranking and alignment settings, and output scaling, color, and TIFF encoding for the actual version.
- **Astronomical context and color interpretation.** Complete the literature review for lunar and planetary lucky imaging, residual noise in stacked images, and the final intensity and color representation. Cite only claims supported by the selected literature and the approved experiment.
