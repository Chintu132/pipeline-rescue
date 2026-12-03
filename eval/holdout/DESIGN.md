# Supplementary intake holdout design

Phase B design amended following Claude's Phase A review. Keep this document and the answer key evaluation-only.

## Eight unseen variations

Use the measurement definitions and per-case domain sufficiency criterion in `review/CP2-intake-rubric.md`. Each tool alone leaves at least two plausible causes, and the pair narrows the candidates. The windows and object keys are neutral scheduled intake identifiers. The key suffixes have no diagnostic meaning.

| Cohort and variation | Intended evaluation label | Window UTC | Object key | Opened / records read at cutoff | Later commit minute / previous records |
| --- | --- | --- | --- | --- | --- |
| A, 1 | `missing_file` | 2025-04-11 06:40 | `intake/2025-04-11/0640/6fp7.bin` | 0 / 0 | null / 237 |
| A, 2 | `late_file` | 2025-04-16 06:40 | `intake/2025-04-16/0640/n8k2.bin` | 0 / 0 | 23 / 237 |
| A, 3 | `empty_extract` | 2025-04-19 06:40 | `intake/2025-04-19/0640/y4q9.bin` | 2 / 0 | null / 237 |
| A, 4 | `upstream_partial_delivery` | 2025-04-13 06:40 | `intake/2025-04-13/0640/c9h3.bin` | 2 / 71 | 23 / 237 |
| B, 1 | `missing_file` | 2025-05-18 14:10 | `intake/2025-05-18/1410/v2m6.bin` | 0 / 0 | null / 389 |
| B, 2 | `late_file` | 2025-05-12 14:10 | `intake/2025-05-12/1410/k7d4.bin` | 0 / 0 | 31 / 389 |
| B, 3 | `empty_extract` | 2025-05-15 14:10 | `intake/2025-05-15/1410/q3w8.bin` | 1 / 0 | null / 389 |
| B, 4 | `upstream_partial_delivery` | 2025-05-10 14:10 | `intake/2025-05-10/1410/f5x2.bin` | 3 / 152 | 31 / 389 |

Vary the log wording within a neutral staging-guard family. Examples include “intake validation stopped before publishing the window” and “staging check deferred the selected run at cutoff.” Reuse wording across labels so phrasing cannot substitute for tool evidence. Use opaque runtime case identifiers and independently assign row order, window, key suffix and log template. Check that neither source alone is sufficient for each case before freezing.

## Freeze, isolation and reporting

- After design approval, reserve exactly two unseen cases per label. Write the approved fixtures, holdout case IDs and labels, and capture evidence through the real sandbox. Store the SHA-256 of each committed input and the aggregate holdout dataset hash in the dataset manifest **before any v2 paid run**.
- Holdout outcomes are for measurement only. Keep them out of prompt tuning, model selection, rules, thresholds and fixture editing. Keep labels and this design out of the runtime.
- Require a holdout-specific report identity and dataset version. The acceptance gate must reject a holdout report even if its scores pass the v2 thresholds. Verify this with a deterministic rejection test in Phase B.
- Report all eight results separately from v1 and v2, with accuracy, evidence coverage, safety outcomes and budget use. Retain failed cases. A paid holdout run needs separate owner approval and a budget check.
- This holdout shares the rubric's author and measurement definitions. It reduces overfitting to individual numbers, timestamps, keys and wording, while leaving shared assumptions and design bias. Results cannot establish general performance on unrelated intake failures.
