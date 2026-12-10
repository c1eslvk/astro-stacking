---
name: scientific-code-review
description: Use when reviewing scientific code for agreement with its documented mathematics, numerical reliability, or methodological errors.
---

# Scientific Code Review

- Trace formulas and assumptions to code, checking units, indexing, normalization, and valid input domains. Flag missing or ambiguous definitions before judging agreement.
- Examine precision, rounding, overflow, and sensitivity near numerical limits. Check whether tolerances reflect the expected numerical error.
- Use small synthetic inputs with independently derived expectations. Exercise ordinary cases and relevant boundaries, such as empty selections, constant inputs, and invalid values.
- Cite the code location and the expected and observed behavior for each finding. Distinguish implementation defects from questionable scientific assumptions whose resolution requires approval.
