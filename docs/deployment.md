# Deployment readiness

**Status: Not deployed.** The documented release path is a proposal for a synthetic, recorded demonstration. No cloud URL, cloud health check or public access control has been verified.

## Recommended hosting

Use one Render Docker web service and one dedicated Neon PostgreSQL database in nearby regions. Serve the app from the existing image on port `8000` and configure Render's `PORT` value to match. PostgreSQL holds the persistent application state. Include neither the Airflow containers nor the Airflow credentials. Begin with the v2 replay adapter and the server's model key unset.

For the approved rollout, the owner connects Render to the published `pipeline-rescue` repository only. Select the Docker runtime and Free instance, disable auto-deploy and manually deploy the reviewed `main` SHA. The rollout uses one app service and one database. [Render web services](https://render.com/docs/web-services)

### Cost estimate

| Item | Monthly planning estimate |
| --- | --- |
| Render free web service | $0 within included limits. The current free pool is 750 instance hours per workspace. After 15 idle minutes it can sleep. Shared usage, cold starts, bandwidth and build limits matter. |
| Neon free PostgreSQL | $0 within current limits. Neon lists 100 CU-hours and 1 GB of storage per free project. Review the account limits and actual database usage. |
| Recorded demo | $0 in OpenAI usage. The server key stays unset. |
| Optional always-on application | Render advertises a paid service from $7/month. It requires separate spending approval. |
| Optional approved model use | At 24 reserved requests/day and $0.0032 reserved per request, the default call ceiling represents $2.3808 of reservations over 31 days. Actual OpenAI billing depends on usage. The configured session and daily monetary limits may lower the allowance. |

Prices and limits were checked on 2026-12-03. Recheck plans, private-registry quotas, bandwidth, build minutes and billing settings before any provisioning. The $0 estimate assumes the free tiers cover actual usage. Render can suspend free services for unusually high outbound traffic, including external database use. [Render free limits](https://render.com/docs/free) · [Render Docker pricing](https://render.com/hosting/docker) · [Neon pricing](https://neon.com/pricing)

## Server settings and database

| Setting | First hosted demonstration |
| --- | --- |
| `PIPELINE_RESCUE_HOSTED` | `1`, as baked into the image |
| `PIPELINE_RESCUE_ADAPTER` | `replay` |
| `PIPELINE_RESCUE_DATASET` | `v2` |
| `PORT` | `8000` to match the image command |
| `FORWARDED_ALLOW_IPS` | Set to `*` on the approved Render service only, after confirming that the application port receives public requests exclusively through Render's load balancer. |
| `DATABASE_URL` | Owner-entered secret for the dedicated demo role. Use the direct Neon connection string with `sslmode=verify-full&sslrootcert=system`. |
| `OPENAI_API_KEY` | Leave unset for a public recorded demo. Keep credentials in the host secret store if live access is later approved. |
| `OPENAI_MODEL` | `gpt-6-luna` for separately approved live use. |
| `PIPELINE_RESCUE_DEMO_SESSION_USD`, `PIPELINE_RESCUE_DEMO_DAILY_USD` | Leave unset for recorded mode. Both must be set to positive owner-approved limits to enable live use. |
| `PIPELINE_RESCUE_DEMO_SESSION_RUNS`, `PIPELINE_RESCUE_DEMO_DAILY_CALLS` | Defaults are two runs and 24 reserved requests per UTC day. The global allowance is about four six-request investigations. |
| `PIPELINE_RESCUE_MAX_MODEL_CALLS` | Defaults to six per run. This limit is separate from the daily cap. |

Use a separate database and role that can create and own the app tables in the demo schema, without access to unrelated databases or Airflow metadata. The container command runs `python -m app.db` for the base schema and trace migration, then `python -m app.demo_limits` for the budget tables. Start with a direct Neon connection to avoid pooler behavior during schema initialization. Check both the migration logs and the app health response after redeploy or cold start. The app needs no customer data seed. Synthetic tool evidence is bundled as read-only files. [Neon secure connections](https://neon.com/docs/connect/connect-securely)

## HTTPS, sessions and abuse prevention

- Use Render's managed HTTPS endpoint. Render terminates TLS before forwarding HTTP to the application. The app uses the forwarded scheme to set its `Secure` cookie flag. The CP3 rollout sets `FORWARDED_ALLOW_IPS=*` only for the Render service behind the verified load balancer. Never use this value on a directly reachable origin or a local test server. Confirm the hosted cookie has `Secure`, `HttpOnly` and `SameSite=Strict`, and confirm that plain HTTP redirects to HTTPS. An insecure cookie or unverified proxy boundary blocks release. [Render web services](https://render.com/docs/web-services) · [Uvicorn proxy settings](https://uvicorn.dev/settings/)
- Hosted mode disables `/docs`, `/redoc` and `/openapi.json`. Native local development retains them. This reduces public surface area and discoverability. It does not replace authorization on the actual endpoints. [FastAPI OpenAPI settings](https://fastapi.tiangolo.com/tutorial/metadata/#openapi-url)
- Public recorded mode serves only synthetic evidence and read-only recorded diagnoses. The anonymous demo cookie scopes incidents and proposals within the API. It does not establish an account identity. Do not put customer or employee data in the app or database.
- Start access with an approved review audience. A public recorded demo still consumes CPU, database connections and bandwidth. Monitor rates and errors. Arrange provider or edge rate limits for repeated session creation and expensive routes before opening to broad traffic if needed. For any later live-model release, require an approved access control in front of the origin, prevent bypass around it and keep the provider key limited to a dedicated project. The current app has no login or per-IP rate limiter.
- Model reservations are atomic and shared across app instances using the database. New session cookies can reset an individual session allowance, so the global daily reservation limits are essential. Failed or interrupted requests retain reservations. These are app controls scoped to this deployment. Provider billing alerts are additional visibility. Set an explicit daily USD limit and monitor actual usage before enabling live mode.
- Retain the labeled v2 attempt 01 fallback. An unavailable provider, missing key or spent allowance can return a matching recorded view. Recorded traces do not create proposals. Hosted recovery from an approved proposal is simulation only.

## Deployment procedure after approval

1. Obtain release and operations approval for the exact commit, hosting and any spend. Run the full tests, the focused reuse gate, the local Docker/browser checks and the image-isolation check from that commit. Save the commit and image digest together.
2. Create the approved database with the scoped demo role and store its TLS connection string in the host settings. Confirm retention and restore options. No Airflow credentials, evaluation labels, provider captures or private notes belong in the runtime.
3. Before provisioning the web service, run the CP3 low-resource local check at 0.1 CPU and 512 MiB. Test the browser and API and time the evidence and recorded views for three incidents. Stop if any evidence load takes over 15 seconds or the container is OOM-killed. Restore the local app's normal limits afterwards.
4. The owner creates one Free Docker web service from the reviewed GitHub repository, turns off auto-deploy and sets `/health` as the health check. Enter the server settings above and deploy the reviewed SHA manually. Leave the model key and both USD caps unset. If the provider requires a payment method, a paid plan or extra spending, stop for owner approval. [Render health checks](https://render.com/docs/health-checks)
5. If the deployment logs show a database TLS or certificate error, the owner may use the CP3-approved fallback to Neon's direct connection string with `sslmode=require&channel_binding=require`. Record the mode used. This fallback encrypts the connection with channel binding and does not perform the same hostname verification as `verify-full`. [Neon secure connections](https://neon.com/docs/connect/connect-securely)

### Verification and release decision

Run these after explicit deployment approval, using the actual HTTPS URL and a recorded-only launch. A locally tested release is not a hosted result.

1. Match the running image digest to the reviewed Git commit. Confirm the database setup and a successful HTTPS `/health` showing both the app and database ready. Check a cold start and a restart.
2. Set `DEMO_BASE_URL` to the approved HTTPS endpoint and run `python -m pytest -q tests/test_release.py -m hosted`. It verifies HTTPS, recorded v2 mode, protected session cookies, API-doc visibility and recorded evidence. It makes no model calls.
3. In a browser, check desktop and mobile, choose a synthetic incident and open its recorded diagnosis. Verify its provenance and read-only recovery panel. Inspect headers, session behavior and the network log for secret exposure. A simulated workflow with new proposals can be verified locally using the deterministic provider fixture.
4. Send the verified URL, timestamp, image digest, tested SHA and results for review. Keep the public link withheld if health, cookie or replay-only checks fail. [Demo walkthrough](demo.md)

### Monitoring, rollback and shutdown

Use Render logs, health and resource metrics alongside Neon compute, storage and connection metrics. Watch cold-start duration, HTTP 5xx and 429 responses, database errors and request volume. If live model use ever receives approval, also reconcile provider charges against the app's reservation and trace counters. Retain only synthetic incident data and useful trace metadata.

To roll back, redeploy the prior reviewed image by digest. Confirm the digest is still available and the schema is compatible with that image. Keep the model key absent, then repeat HTTPS, cookie and replay checks. Database schema and data require their own restore plan. Image rollback does not restore PostgreSQL. [Render rollbacks](https://render.com/docs/rollbacks)

To pause a demo, remove any enabled model key, revoke its credentials if no longer needed, and suspend the web service in the host dashboard. Check that the URL is unavailable and the provider has no new usage. For permanent teardown, get approval before deleting the app, database or registry image. Export any authorized synthetic audit evidence first, revoke secrets and review billing for remaining resources. [Render service suspension](https://render.com/changelog/suspend-and-resume-services-in-bulk-from-the-render-dashboard)
