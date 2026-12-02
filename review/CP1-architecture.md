# Claude checkpoint 1 — decision and amendment record

2026-12-01. Claude result supplied by owner: Pipeline Rescue REVISE (no redesign); PropIntel GO with amendments 3, 5, 8. Owner authorizes Codex PR01 once amendments are applied. All eight applied; no second Claude review claimed.

1. PR02 realistic raw logs, no labels or obvious synonyms, 6+ multi-tool cases, label leakage test.
2. PR03 propose_action validates/returns payload only; PR04 FastAPI app/incidents.py persists it. No MCP DB writes.
3. PR07/PI06 default live small model, app-enforced session and daily model-call caps; no demo token; fallback real eval traces labeled date/SHA.
4. PR05 one live clear/retry of one task instance via pinned Airflow REST API; no backfill.
5. Independent repositories, per-repo README/STATUS/CI/live link.
6. Deterministic tests every PR, conditional live eval on relevant changes or manual dispatch, fail closed where required.
7. Airflow metadata role check moved PR01 to PR02.
8. PI05 eval uses hand-calculated mini fixture DB, not 24-community demo data.

Evidence: revised planning documents only; no Git SHA, code diff, tests, eval, or cloud resources. PR01 Ready to start / Verified N. PropIntel deferred. CP2 and CP3 remain pending.
