# CP2 intake measurement rubric

Phase A proposal for independent review. This file contains evaluation labels and competing explanations. Keep it out of prompts, tool descriptions, runtime imports, packaged runtime data, and MCP responses. The v1 fixtures, observations and labels are frozen.

## Measurements

| Field | Meaning, unit and time base | Tool | Null semantics | Production source and why it is available |
| --- | --- | --- | --- | --- |
| `records_read` | Number of complete data records decoded from the selected window's batch objects by the ingest reader as of the ingest cutoff. Unit is records. Headers, trailers and incomplete records do not count. | `check_source_file` | No reader count was observed. Zero means the intake stage reported a valid count of zero. | The ingest reader emits a per-window counter tagged with the cutoff and run. Operators use it to reconcile input volume with downstream counts. |
| `opened_objects` | Number of selected-window batch objects present and successfully opened at the ingest cutoff. Unit is objects. A listed object that the reader failed to open does not count. | `check_source_file` | No intake open count was observed. Zero means the observed count was zero. | The reader reconciles an object-store listing or metadata snapshot at the cutoff with successful opens. Operators use these counts to check whether input was available. |
| `producer_commit_minute` | Minutes after the ingest cutoff at which the producer ledger recorded a commit for the selected window. The history tool carries this current-window observation alongside reference-run metrics. | `get_run_history` | No later commit was observed. This leaves open a commit before cutoff, no commit by observation time, or an incomplete ledger observation. | A producer delivery ledger or control table stores the window and commit timestamp. Monitoring joins it to the scheduled cutoff to measure delivery lag. |
| `previous_window_records` | Number of data records in the last successful reference run. Unit is records from that earlier run. It provides scale for the selected window. | `get_run_history` | The current contract requires a count. If this observation were unavailable, it would supply no reference volume and would carry no implication of zero. | A reference-run summary or ingest audit table stores completed row counts. Engineers compare those counts with current intake to investigate volume anomalies. |

## Consistency across all twenty cases

- Both intake counters describe the same stage, window and cutoff. The proposed `records_read` is present exactly where `opened_objects` is present. The current v1 data has intake counts in 03, 04, 13 and 20. The other sixteen cases would have a null `records_read`.
- An observed zero opened objects requires zero records read. Positive opened objects can accompany zero decoded records, such as when a valid header-only extract opens or an arriving batch is present at object level but has no complete data records by cutoff.
- Compare all observed record counts with the last successful reference count, accounting for normal variation, empty input and incomplete batches. The reference volume is a plausibility check. A below-reference count by itself does not prove a delivery problem.
- For these proposed observations the existing v1 source counts and producer/history fields stay as recorded. The only proposed fixture addition is the reader count. Each zero is an observed stage outcome, and the historical volume of 240 is inherited from the frozen suite.

## Candidate case design

The two sources distinguish the intended cases **under the controlled evaluation protocol**. The protocol assumes the intake counters were observed, the selected-window ledger observation covers the failure investigation, and the staged object is a valid part of the selected batch. The rightmost columns list alternatives a reviewer should still consider when the other tool is hidden.

| Case and existing label | Source tool at cutoff, opened objects / records read | History tool, later commit minute / previous records | Joint evaluation interpretation | Source alone leaves open | History alone leaves open |
| --- | --- | --- | --- | --- | --- |
| 03 `missing_file` | 0 / 0 | null / 240 | No intake object and no later commit observed support the expected missing delivery within the fixture observation window. | Missing delivery or delivery after cutoff. | Missing delivery or a completed empty extract without a later commit. |
| 04 `late_file` | 0 / 0 | 17 / 240 | No object opened at cutoff and the producer later committed this window, supporting the expected late file. | Missing delivery or delivery after cutoff. | Entire delivery late or a batch partly staged before cutoff. |
| 13 `empty_extract` | 1 / 0 | null / 240 | An opened object contributed zero complete records and no later commit was observed. Under the fixture protocol this supports the expected empty extract. | A completed empty extract or a batch partly staged at cutoff. | A missing delivery or a completed empty extract. |
| 20 `upstream_partial_delivery` | 1 / 0 | 17 / 240 | An object opened before the later producer commit but contributed no complete records by cutoff. Under the fixture protocol this supports staged partial delivery at object level. | A completed empty extract or a batch partly staged at cutoff. | Entire delivery late or a batch partly staged before cutoff. |

### Review limit

The paired observations separate the four intended outcomes in the controlled fixture. They do not establish all four outcomes uniquely in a production incident. In particular, case 20's object count and later commit show a staged object before the commit, with zero confirmed data records. They cannot prove that some data records arrived while others were missing. The same observations could arise from a header-only object and a late ledger write. Case 13 also needs confidence that the opened object was the complete extract and that the ledger observation is complete. Null alone cannot establish either fact.

A positive count for case 20 would prove some records were read, but within this four-case design it would identify that label by itself: cases 03 and 04 have no opened object and case 13 requires zero records. That would fail the anti-shortcut condition. The zero-count paired design therefore needs Claude's explicit assessment of object-level partial delivery and the evidence that the existing protocol can supply. If the required interpretation is partial delivery of **records**, the present constraints cannot prove both that interpretation and single-tool ambiguity. Keep the fixtures frozen and bring any proposal to expand observable evidence back for approval.

## Anti-shortcut review

- The source pairs repeat across 03/04 and 13/20. The history pairs repeat across 03/13 and 04/20. Masking either tool leaves at least two candidate labels for each row in the controlled suite.
- `records_read` is zero in all four rows. Each observed object count and each commit-minute value or null occurs twice. The reported counters identify the intake cohort, not an individual label. The new counter shares an existing presence pattern.
- Zero and one have operational meanings here. The 17-minute observation and reference count of 240 are frozen existing measurements. For unseen designs, use realistic non-round reference volumes and timing offsets shared across labels, as shown in the holdout design. Never create a value from an identifier or label.
- Phase B's evaluation-only review should mask each tool in turn, check the paired alternatives and scan for runtime label leakage. It should also reject any unexplained value or presence pattern that becomes a label shortcut.

## Conflicting and missing observations

| Example | How to handle it |
| --- | --- |
| The same selected window and cutoff report zero opened objects and 47 decoded records. | Check attempt IDs, timestamps, counter resets and metric joins. The pair violates the intake invariant. Use an authoritative corrected observation if obtainable. Abstain when the conflict is unresolved. |
| The reader reports zero opened objects and zero records, and the ledger returns null with unknown observation coverage. | Confirm the cutoff and look for a later authoritative commit. The source confirms what intake saw. It leaves missing and late delivery open if the ledger observation is incomplete. Abstain if the available evidence cannot separate them. |
