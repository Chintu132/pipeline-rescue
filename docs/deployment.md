# Deployment

The public demo runs on Google Cloud Run at https://pipeline-rescue-elfvf4d5na-uc.a.run.app (region `us-central1`). It uses a Neon PostgreSQL database and starts in recorded mode. No model key is set, so visitors see the saved investigations and nothing calls a model. All incident data is synthetic.

## How it is hosted

- One Cloud Run service built from the repo's `Dockerfile`. The container listens on port 8000.
- One Neon PostgreSQL database for sessions, incidents, traces, the audit trail and the spend counters.
- On start, the container creates or updates its tables (`python -m app.db`, then `python -m app.demo_limits`) and then starts the web server.
- The image has no Airflow, no evaluation labels and no model captures. Airflow only runs in the local sandbox.

## Server settings

| Setting | Value on the public demo |
| --- | --- |
| `PIPELINE_RESCUE_HOSTED` | `1` (set in the image). Turns off `/docs`, `/redoc` and `/openapi.json`. |
| `PIPELINE_RESCUE_ADAPTER` | `replay` (set in the image). Hosted mode refuses to start with anything else. |
| `PIPELINE_RESCUE_DATASET` | `v2` (set in the image). |
| `DATABASE_URL` | Neon connection string, stored as a secret. Use the direct (not pooled) connection with TLS. |
| `FORWARDED_ALLOW_IPS` | `*`, so the app sees the HTTPS scheme from Cloud Run's front end and sets the `Secure` cookie flag. Only use this where the app is reachable only through that front end. |
| `OPENAI_API_KEY` | Not set. Setting it, together with the two USD caps, turns on live diagnosis. |
| `OPENAI_MODEL` | Optional. Only `gpt-6-luna` is accepted for the demo. |
| `PIPELINE_RESCUE_DEMO_SESSION_USD` | Not set. Per-session spend cap in USD. Required for live mode. |
| `PIPELINE_RESCUE_DEMO_DAILY_USD` | Not set. Daily spend cap in USD. Required for live mode. |
| `PIPELINE_RESCUE_DEMO_SESSION_RUNS` | Optional. Live runs per session. Default 2. |
| `PIPELINE_RESCUE_DEMO_DAILY_CALLS` | Optional. Model calls reserved per UTC day. Default 24. |
| `PIPELINE_RESCUE_MAX_MODEL_CALLS` | Optional. Model calls per investigation, 1 to 6. Default 6. |

## Live mode and spend caps

Live mode is off. It turns on only when the server has `OPENAI_API_KEY` and both USD caps. Until then, and whenever the model is unavailable or a cap is used up, the app shows the saved recording for that incident and says so on the page.

Before each live diagnosis the app reserves the full maximum cost for it. A failed or interrupted run keeps its reservation. With the defaults that is two runs per session and 24 reserved calls per day, about four full investigations. New browser sessions can reset the per-session count, so the daily cap is the one that matters. The counters live in the database, so they hold across instances. Set a billing alert with the model provider as well, and keep the key limited to a dedicated project.

The app has no login and no per-IP rate limit. If you open live mode to a wider audience, put access control or rate limiting in front of it.

## Deploy a new revision

From the repo root, with the Google Cloud CLI signed in and pointed at the right project:

```
gcloud run deploy <service> --source . --region us-central1
```

This builds the image and rolls out a new revision. The service keeps its existing environment variables and secrets, so you do not need to pass them again. Run the full test suite first.

## Verify a deployment

1. `GET /health` returns `{"app": "ready", "database": "ready"}` over HTTPS.
2. Open the page, pick a failed run and open its recorded investigation. It should show the diagnosis, the recommended next step and a "Recorded evaluation trace" label. Recovery controls stay read-only.
3. Check the session cookie from `POST /sessions`. It must have `Secure`, `HttpOnly` and `SameSite=Strict`. Check that `/docs` and `/openapi.json` return 404.
4. Run the hosted smoke test. It makes no model calls:

```
DEMO_BASE_URL=https://pipeline-rescue-elfvf4d5na-uc.a.run.app python -m pytest -q tests/test_release.py -m hosted
```

## Roll back

Open the service's revisions in the Cloud Run console, or list them with `gcloud run revisions list --service <service> --region us-central1`. Send all traffic back to the previous good revision:

```
gcloud run services update-traffic <service> --region us-central1 --to-revisions <previous-revision>=100
```

Then repeat the checks above. A rollback does not undo database changes. The tables are only added to, so an older revision should still work, but check before relying on it.

## Pause or shut down

To stop new live spend, remove `OPENAI_API_KEY` and revoke the key with the provider. To take the demo offline, delete the Cloud Run service or remove public access to it. Delete the Neon database only when you no longer need the audit data.

[Demo walkthrough](demo.md)
