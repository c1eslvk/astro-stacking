# 4.3 Descriptive and Pareto analysis

## Paired changes and session summaries

For each recording, the analysis retains the measured value, unit and availability of every metric at each configured percentage. Where both measurements are valid, the change from the full-pool stack is

<a id="eq-change"></a>

$$
\Delta m_{r,p}=m_{r,p}-m_{r,100},
$$

where $m_{r,p}$ is the value of a specified metric for recording $r$ at retained percentage $p$, and $m_{r,100}$ is the same metric from the 100% stack of that recording. The difference retains the metric’s units. A positive change in sharpness means a higher detail score. A positive change in on-object noise means greater estimated residual variation. H1 is assessed by examining both changes at the same percentage in the same recording. H2 concerns the magnitude and direction of local contrast changes.

Recording-level plots will show absolute values and paired changes at the tested percentages. The main comparison uses complete recording sets with verified geometry and region coverage. Valid results from incomplete sets are retained for auxiliary reporting. When a reference value is unavailable, the corresponding change is also unavailable. A failed metric is reported with its reason and does not erase valid values for other metrics. In particular, a missing background measurement is recorded as unavailable and remains distinct from a measured zero.

Within each session, the median paired change will be reported for each metric configuration and percentage, along with the number of contributing recordings. For each object, individual session summaries will be shown alongside a description of their spread. Reporting by session preserves the grouping of the observations and prevents a session with more recordings from automatically receiving greater weight. Stack variants and regions from the same recording share inputs, and recordings from one session share observing conditions [@Lazic2010]. The comparison for H3 examines whether the direction of sharpness and noise changes recurs at the same percentages and how large those changes are. Comparisons among objects remain descriptive because image scale, target structure and region content can affect the measurements.

## Pareto dominance and recurrence

The two criteria for each complete, verified recording are higher detail sharpness and lower estimated on-object noise. For two tested percentages $a$ and $b$ in the same recording, let $S_a$ and $S_b$ be their detail sharpness scores, and let $E_a$ and $E_b$ be their on-object noise estimates. Each metric retains its approved units. Percentage $a$ dominates $b$ when

<a id="eq-pareto"></a>

$$
S_a \geq S_b,\qquad E_a \leq E_b,\qquad
(S_a>S_b\ \text{or}\ E_a<E_b).
$$

The Pareto front contains the tested variants for which no other tested variant is at least as favorable on both criteria and strictly better on one [@Boyd2004, sec. 4.7.3]. The comparisons use unrounded finite values. Variants with identical values on both criteria cannot dominate each other and may both appear on the front. Because each recording uses one common reference per metric, subtracting its reference value from every variant preserves dominance. Local contrast, background noise and relative color stability accompany the front as descriptive context.

A recording contributes a front only if both criteria are available at every configured percentage. Within a session, recurrence for a percentage is the number of eligible recordings in which that percentage is on the front divided by the total number of recordings eligible for a full front in that session. The numerator, denominator and exclusions will be reported with the relevant measurement magnitudes. With no eligible recording, recurrence is unavailable. A recording can contribute several percentages to the front, so the recurrence fractions across percentages need not sum to one.

Front membership records a trade-off among the tested variants. Even small differences can alter membership, so any practical interpretation will consider the magnitude and repeatability of changes. Any practical recommendation applies to the measured settings and observing conditions. Intermediate percentages remain untested.

## Rules awaiting approval

The session median, the two Pareto criteria and the session recurrence denominator are agreed. The dispersion summaries, quantitative agreement rule, handling of near-zero changes and presentation of Pareto recurrence across sessions require author approval before main analysis. Any practical similarity threshold requires a rationale. Near-zero handling concerns the interpretation of changes and agreement. The approved dominance comparisons use unrounded values. Formal hypothesis tests remain optional and require prior supervisor consultation and a prespecified plan that respects the recording and session structure.
