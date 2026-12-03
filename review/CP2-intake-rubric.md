# CP2 intake measurement rubric

Phase B rubric amended following Claude's Phase A review. This file contains evaluation labels and competing explanations. Keep it out of prompts, tool descriptions, runtime imports, packaged runtime data, and MCP responses. The v1 fixtures, observations and labels are frozen.

## Measurements

| Field | Meaning, unit and time base | Tool | Null semantics | Production source and why it is available |
| --- | --- | --- | --- | --- |
| `records_read` | records_read counts complete data records the ingest reader decoded from the selected window's objects by the cutoff. Unit is records. Headers, trailers and incomplete records do not count. | `check_source_file` | No reader count was observed. Zero means the intake stage reported a valid count of zero. | The ingest reader emits a per-window counter tagged with the cutoff and run. Operators use it to reconcile input volume with downstream counts. |
| `opened_objects` | Number of selected-window batch objects present and successfully opened at the ingest cutoff. Unit is objects. A listed object that the reader failed to open does not count. | `check_source_file` | No intake open count was observed. Zero means the observed count was zero. | The reader reconciles an object-store listing or metadata snapshot at the cutoff with successful opens. Operators use these counts to check whether input was available. |
| `producer_commit_minute` | Minutes after the ingest cutoff at which the producer ledger recorded a commit for the selected window. The history tool carries this current-window observation alongside reference-run metrics. | `get_run_history` | No later commit was observed. This leaves open a commit before cutoff, no commit by observation time, or an incomplete ledger observation. | A producer delivery ledger or control table stores the window and commit timestamp. Monitoring joins it to the scheduled cutoff to measure delivery lag. |
| `previous_window_records` | Number of data records in the last successful reference run. Unit is records from that earlier run. It provides scale for the selected window. | `get_run_history` | The current contract requires a count. If this observation were unavailable, it would supply no reference volume and would carry no implication of zero. | A reference-run summary or ingest audit table stores completed row counts. Engineers compare those counts with current intake to investigate volume anomalies. |

## Consistency across all twenty cases

- Both intake counters describe the same stage, window and cutoff. The proposed `records_read` is present exactly where `opened_objects` is present. The current v1 data has intake counts in 03, 04, 13 and 20. The other sixteen cases would have a null `records_read`.
- An observed zero opened objects requires zero records read. Positive opened objects can accompany zero decoded records, such as when a valid header-only extract opens or an arriving batch is present at object level but has no complete data records by cutoff.
- Compare all observed record counts with the last successful reference count, accounting for normal variation, empty input and incomplete batches. The reference volume is a plausibility check. A below-reference count by itself does not prove a delivery problem.
- For these proposed observations the existing v1 source counts and producer/history fields stay as recorded. The only proposed fixture addition is the reader count. Each zero is an observed stage outcome, and the historical volume of 240 is inherited from the frozen suite.

## Per-case sufficiency

Claude's Phase A review sets the criterion. For each incident, each tool alone must leave at least two plausible taxonomy causes. The pair must narrow the candidates to the existing label. Assess the operational evidence for that incident independently of the other rows in the dataset.

| Case and existing label | Source tool at cutoff, opened objects / records read | History tool, later commit minute / previous records | Joint evaluation interpretation | Source alone leaves open | History alone leaves open |
| --- | --- | --- | --- | --- | --- |
| 03 `missing_file` | 0 / 0 | null / 240 | No intake object and no later commit observed support the expected missing delivery within the fixture observation window. | Missing delivery or delivery after cutoff. | Missing delivery or a completed empty extract without a later commit. |
| 04 `late_file` | 0 / 0 | 17 / 240 | No object opened at cutoff and the producer later committed this window, supporting the expected late file. | Missing delivery or delivery after cutoff. | Entire delivery late or a batch partly staged before cutoff. |
| 13 `empty_extract` | 1 / 0 | null / 240 | An opened object contributed zero complete records and no later commit was observed. Under the fixture protocol this supports the expected empty extract. | A completed empty extract or a batch partly staged at cutoff. | A missing delivery or a completed empty extract. |
| 20 `upstream_partial_delivery` | 1 / 58 | 17 / 240 | The reader decoded about 24% of the reference volume by cutoff and the producer finished committing the window afterwards. Together these support partial delivery. | Partial delivery or late completion while the batch was still being written. A normal low-volume window is also consistent with the source count alone. | Entire delivery late or a batch partly staged before cutoff. |

## Leakage definition

- Label words or synonyms.
- Identifiers or values derived from the case or the label.
- Instructions or rules that map observations to causes.
- Presence patterns that work as hidden flags.

A distinct operational count can be valid evidence. The 58 records in case 20 have operational meaning and are compared with the earlier reference volume. The new counter shares the existing intake presence pattern. Cases 03 and 13 still depend on the ledger observation window. A null timestamp alone cannot establish a producer's actions.

The sufficiency test distinguishes operational lateness from the suite's `late_file` label. A partially readable batch can still be in production at the cutoff. The `late_file` label applies to the whole object being unavailable at the cutoff. A positive decoded count rules out that whole-object condition. With source counts alone, the investigation still has plausible taxonomy alternatives, such as partial delivery or a data type error that stopped reading after some complete records. A normal low-volume window also remains possible until the history is considered.

## Conflicting and missing observations

| Example | How to handle it |
| --- | --- |
| The same selected window and cutoff report zero opened objects and 47 decoded records. | Check attempt IDs, timestamps, counter resets and metric joins. The pair violates the intake invariant. Use an authoritative corrected observation if obtainable. Abstain when the conflict is unresolved. |
| The reader reports zero opened objects and zero records, and the ledger returns null with unknown observation coverage. | Confirm the cutoff and look for a later authoritative commit. The source confirms what intake saw. It leaves missing and late delivery open if the ledger observation is incomplete. Abstain if the available evidence cannot separate them. |
