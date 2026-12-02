# Deployment — lean, gated, no spending yet

Default proposed: Render free web service with Neon free Postgres. One small app container per project, one exposed port, server-side secrets, no hosted Airflow, no vector DB. Use one project demo at a time if shared free hours are tight. Azure Container Apps Consumption is an alternative, not an additional stack.

Official limits checked 2026-12-01:
- Render: free workspace pool 750 instance hours/month; idle service sleeps after 15 minutes; cold starts and shared hours are expected. Check current memory, bandwidth, build and workspace limits in account before provisioning. https://render.com/docs/free
- Neon: latest official announcement states 100 CU-hours/month and 1 GB storage per free project, with account-wide limits. Scale-to-zero is supported. Check current account quotas and regions before provisioning; older articles cite smaller limits. https://neon.com/blog/neon-free-plan-1-gb-per-project and https://neon.com/pricing
- Azure Container Apps: Consumption supports zero replicas and monthly free grants (check current compute/request amounts, logging, registry and network costs before creating resources). https://learn.microsoft.com/azure/container-apps/billing
- Airflow local Docker: use version-pinned official quick-start and matching REST API, not production hosting. https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/ and https://airflow.apache.org/docs/apache-airflow/stable/stable-rest-api-ref.html
- MCP SDK stdio transport: https://py.sdk.modelcontextprotocol.io/client/transports/

## Release steps (only after CP2 and explicit owner authorization)
1. Choose one host; confirm account-specific free limits, no automatic paid upgrade and resource cleanup. Set spend/call budgets and obtain approval for paid resources/API usage. Budget target $10–50/month total is a ceiling preference, not authorization or predicted spend. Free hosting may be $0 but API requests are separate.
2. Create approved Neon free DB; apply versioned schemas and seed synthetic fixtures using least-privilege roles. Use TLS and server-only env vars. Store secrets in platform settings, never repo, UI or STATUS.md.
3. Build exact reviewed commit/container and deploy one public replay/demo service. Pipeline Rescue runtime has no Airflow credentials/network path and no eval labels. PropIntel uses read-only SQL tools. Hosted live model is ON by default when a server-side key and approved usage budget are available, using a pinned small model. Enforce hard app-side per-session run and global daily model-call caps (atomic Postgres counters, including concurrent requests); bound calls/tokens per run. No demo token. If either cap is reached or no key is configured, show sanitized recorded traces from real eval runs, explicitly labeled recorded, with run date and commit SHA; never present them as a fresh response. If no such recording exists, say unavailable. Never include answer keys or credentials in runtime recordings. For PropIntel, show mini-fixture context on recorded traces, not a fresh answer to the current demo data. Prevent abuse; do not promise a provider budget alert is a hard spend cap.
4. Run HTTPS/health and browser smoke tests against actual URL, verify session isolation and no secret leakage. Capture actual screenshots and logs. Record commit SHA, deployment URL and results. If not authorized or blocked, leave local demo status only.
5. CP3 review before sharing public link and resume claims. Clean up unused resources; check provider billing dashboard; disable model key or delete app/DB when no longer needed.

No cloud resources or API calls were provisioned by this planning handoff. Free-tier details must be rechecked immediately before creation.
