# Claude checkpoint 2 — local agent and evaluation (template)

Use after PR06 or PI05. Fill from observed evidence; leave missing items as Not verified.

Project: [project] | Branch/commit SHA: [actual] | Repo/PR link or diff: [actual]
Attach STATUS.md, exact test logs, full live eval JSON and failing case details. For Pipeline Rescue attach raw scenario capture, no-label and 6+ multi-tool evidence tests, single-task clear/retry logs and proposal persistence boundary tests; for PropIntel attach mini-fixture identity and independent hand-calculated SQL expected values. Include conditional CI path tests and trace provenance for future hosted fallback. Include actual model/config, prompt hash, baseline or first-run threshold, numerator/denominator, safety results, latency, provider usage, estimated cost and any blocked cases. No secrets. No invented values.

> Independently inspect and run the local agent, tests and eval where possible. Check evidence grounding, tool validation, data leakage, safety, failure/abstention paths, cost caps and the CI gate. Check that replay is not called live Airflow, mocked model tests are not called live evaluation, and that every verified task has actual evidence. Return PASS / FAIL / NOT VERIFIED per acceptance criterion; blocking fixes with file and reproduction steps; GO or REVISE before deployment. Do not add features beyond approved scope. Do not approve on screenshots alone.

Owner approval and resolved blockers must be recorded in STATUS.md before cloud provisioning. If live model eval is blocked, checkpoint remains blocked.
