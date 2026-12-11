# 5.1 Requirements and component boundaries

The application is designed to evaluate the unsharpened TIFF stacks described in §3.2 and apply the recording-level comparisons defined in Chapter 4. Acquisition, preprocessing in PIPP, and frame selection and stacking in AutoStakkert! take place outside the application. The application takes the experiment registry, finished stacks, saved regions of interest (ROIs), and selected analysis configuration. It must preserve TIFF samples, confirm that region verification has been recorded, and report which measurements and comparisons are available. Results are written to a separate run directory.

The design specifies a single local Python 3.12 package. Its command-line interface (CLI) and desktop graphical user interface (GUI) will call the same workflow directly. The CLI provides explicit validation and analysis commands for one recording or the full registry. The desktop interface is intended for visual review, region editing and verification, analysis, and browsing saved runs. It is planned around Qt Widgets through PySide6 [@QtPython6]. Linked previews will show variants at common magnification and with shared display adjustments, while measurements use the decoded TIFF samples. The implementation plan places the analytical engine and CLI before the desktop interface. Equivalent scientific outcomes and eligibility decisions from the two interfaces are verification criteria for Chapter 6.

The workflow coordinates storage, numerical analysis and reporting. Storage reads and validates the registry and TIFFs and persists run records. The analysis functions receive explicit inputs such as pixels, regions and effective metric parameters. They compute stack measurements, within-recording comparisons and higher-level summaries. Reporting builds tables and figures from these structured results. Common types represent identities, regions, measurements, findings and eligibility without depending on the GUI framework or serialization. This separation allows numerical logic to be checked with known inputs and lets both interfaces reuse the same eligibility rules.

<a id="fig-components"></a>

~~~mermaid
flowchart TD
    external["External acquisition, PIPP and AutoStakkert!"] -->|Finished TIFFs| storage["Storage and input validation"]
    cli["Command-line interface"] --> flow["Shared validation and analysis workflow"]
    gui["PySide6 desktop interface"] --> flow
    flow --> storage
    flow --> analysis["Metrics, comparisons and aggregation"]
    flow --> reporting["Tables, figures and exports"]
    storage --> types["Shared scientific records"]
    analysis --> types
    reporting --> types
~~~

*Figure fig-components. Planned component boundaries. The upper input arrow denotes transfer of finished images. The remaining arrows point from a caller or component to the dependency it uses. Original diagram based on the approved architecture at repository revision `4e0fa33`.*

The workflow is designed to inspect a recording, decode each usable stack once on the normal measurement path, apply all applicable metrics to the same array and release the pixels after measurement. It will retain numerical outcomes for comparisons with the 100% reference and then summarize recordings by session and object. Sequential, on-demand processing limits how many decoded images the engine needs to hold in memory. Measured memory use and run times belong to later verification. The CLI will call the workflow directly. The GUI will schedule long operations on one worker, with progress and cooperative cancellation handled through the shared workflow. A cancellation request can take effect only at a checkpoint, so an active decoding or numerical call may need to finish first.
