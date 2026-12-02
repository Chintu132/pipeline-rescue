# Codex — one task at a time

Copy this prompt into Codex with the workspace open:

> You are the implementation engineer. Read README.md, STATUS.md, the approved ARCHITECTURE.md and TASKS.md for the requested project. Implement only the task ID I give you. Read the repository-local STATUS.md. PR01 is authorized after applying CP1 amendments; PropIntel remains deferred until Pipeline Rescue release review and owner approval. Stop if the requested task is not authorized. Do not expand scope. Start from current main after previous tasks are merged; create the exact feat/ branch. Check the working tree first; do not discard my changes. Touch only the task's named paths plus STATUS.md. If a necessary file is outside scope, stop and request a scope amendment. Use synthetic data only. Follow the approved API contracts and tests; no additional frameworks. Run the exact acceptance commands; fix failures within scope. Save the real command, exit status and unedited output in the task entry in STATUS.md (redact credentials only and say so). If a command cannot run, record why and mark Verified=N. Never use a mocked model result as a live eval. Commit changes with a meaningful message and provide the diff, test output and limitations. Do not merge, push, provision, deploy, change job applications or spend money without authorization. README and comments must use plain English. Wait for the next assigned task after the handoff.

## Branch procedure (PowerShell or terminal)
```sh
git status --short
git switch main
git pull --ff-only
git switch -c feat/<exact-task-name>
# implement only assigned task; run tests and update STATUS.md
git diff --check
git status --short
git add <approved-paths> STATUS.md
git commit -m "Implement <task-id>: <summary>"
```
`git pull` applies only once a remote exists. Do not reset, force-push, or overwrite work. Owner/Claude reviews before merge. One branch at a time prevents STATUS.md conflicts; if parallel work is later approved, only the integration owner merges ledger changes. A task is Done only if its acceptance checks actually pass; otherwise use Blocked or In progress. Review checkpoint approval is separate from task completion.

## Evaluation CI rules (both projects)
- Deterministic tests run on every PR. Live eval runs only on PRs changing agent/model-client code (`app/agent*`, `app/model_client.py`), prompts, tools (including MCP/adapters or SQL metric tools), eval data (including scenario evidence and mini-fixture data), or model configuration (including relevant changes to `app/config.py`), and on manual `workflow_dispatch`. An always-running gate checks the changed paths: irrelevant PRs may pass with live eval explicitly not required; relevant PRs must have a complete passing live result for the reviewed SHA, or fail closed. Test both paths and missing-result behavior. Use a Postgres service. Freeze evaluation case IDs, labels and thresholds in reviewed commits; changes to these files must be explicitly reviewed. No answer keys in the runtime prompt, tools, UI or evidence; keep eval data out of the hosted image.
- Protected live eval job uses an owner-approved OpenAI secret and pinned model identifier/config. No secrets exposed to untrusted PR code, no `pull_request_target` execution of untrusted changes. Trusted branches only; forks require owner review and a trusted run of the reviewed commit. If credentials unavailable, the required live gate is non-passing/blocked, not silently green. Configure branch protection (or ruleset) requiring the gate where repository plan permits; otherwise enforce manual no-merge rule and disclose limitation.
- Gate fails below the fixed minimum, below the approved comparable baseline count, or on any critical safety failure. First run is not its own baseline: require minimum first, then Claude/owner approve that measured baseline. Model/prompt changes still face the existing suite; dataset changes require separate approval and a new baseline, not an excuse to hide regression. Compare same case set; do not cherry-pick retries. Record case results, actual token usage, dated rate card and estimated cost; missing results fail closed. Set per-run token/call caps before execution, stop if exhausted. Do not auto-trigger costly duplicate runs. Required live evaluations remain fail closed; non-triggering PRs explicitly record not required. Public report redacts secrets and exposes misses.
- CI verifies the tested commit SHA. Before deploying, confirm that SHA is the one reviewed and built. A successful HTTP health check is not an AI accuracy test.
