# Claude CP3 release review: Pipeline Rescue (PR08)

> **Owner authorization, 2026-12-03.** In the Claude review session the owner wrote "Authorize B and C". On the earlier GO the owner had authorized A (CP3 record and PR08 fast-forward merge).
>
> **Authorized, exactly as written in the final prompt below:**
> - B: GitHub publication
> - C: recorded-only Render and Neon deployment
>
> **Still required or excluded:**
> - The P2 acknowledgment (personal author email and local Windows paths become public) must still be confirmed by the owner in chat before `git push`. "Authorize B and C" does not cover it.
> - **P2 confirmed, 2026-12-03.** The owner wrote "Yes, publish as-is", accepting public exposure of the commit author email and the local Windows paths. History will not be rewritten.
> - The optional screenshot classification change was **not** approved. Skip B2.
> - No paid plans, payment methods, OpenAI key or paid model calls.

| Item | Value |
|---|---|
| Review date | 2026-12-03 |
| Final evidence commit | `49eb35f333609447fc603a34af360a1953f330c8` (`feat/pr-release-docs`) |
| Tested implementation | `d5add15bb676e15f5c7cb6b63eec632c541ab963` (`49eb35f` changes STATUS.md only) |
| Base | local `main` `7c6c5e1` (fast-forward possible) |
| Inputs | `git diff main 49eb35f`, README, `docs/{demo,deployment,resume-evidence}.md`, root `DEPLOYMENT.md`, `PR08-CP3-review.zip`, a full Git history scan (49 commits, all refs), official Render, Neon and Uvicorn documentation (fetched 2026-12-03) |
| Reviewer actions | Ran the gate, fingerprint check and release and replay tests in a temporary detached worktree, offline with no key, then removed it. No model calls, pushes, deployments or account actions. No project edits except this file. |

## Decisions

| Decision | Result | Material items |
|---|---|---|
| **PR08 local merge** | **GO** | None. |
| **Public GitHub publication** | **REVISE (pre-push only, inside the final prompt)** | **P1:** the root `DEPLOYMENT.md` is an early plan that says "Hosted live model is ON by default…". That contradicts the reviewed recorded-only release. **P2:** owner acknowledgments for the author email and local paths (see Security). |
| **Recorded-only hosted deployment** | **REVISE (runbook correction, inside the final prompt)** | **H1:** as written, the hosted session cookie will **not** get `Secure`. Render "terminates SSL … then forwards those requests to your web service over HTTP". Uvicorn trusts proxy headers only from 127.0.0.1 and ::1 by default. The app derives `Secure` from `request.url.scheme`, so the hosted smoke test (which asserts `secure`) would fail, and the runbook itself treats that as a release blocker. The fix is configuration only: set `FORWARDED_ALLOW_IPS=*` on the Render service, where the container is reachable only through Render's load balancer. Then verify with the existing hosted test. |

None of these requires another review cycle. Codex applies P1 and H1 in the final prompt below and reports the outputs. The owner authorizes each outward step.

## 1. Release documentation

- **README:**
  - **Accurate and recruiter-readable.** It explains the problem, what you can do, the Mermaid architecture, a component and decision table, the investigation flow, Docker run steps, the evaluation table, limitations, and the deployment status "Not deployed".
  - **Claims match the code:**
    - six MCP tools over stdio
    - the bounded loop with pinned `gpt-6-luna`
    - evidence validation and abstention
    - session-scoped approval with stale and cross-session checks and a transactional claim
    - atomic reservations and their defaults
    - recorded read-only fallback
    - hosted mode hiding `/docs`, `/redoc` and `/openapi.json` (`openapi_url=None`, tested 200 locally and 404 in hosted mode)
    - `HttpOnly`/`SameSite=Strict` cookies, with `Secure` conditional (see H1)
- **Evaluation table:** v1 attempts 01 (incomplete), 02 (15/20, 5/6, gate failed) and 03 (16/20, 5/6) match the retained reports. v2 attempts 01 (20/20, 6/6, passed) and 02 (19/20, 5/6, failed), the holdout (7/8, 8/8, excluded) and the pooled 39/40 and 11/12 are reported separately, with no v1→v2 delta.
- **`docs/resume-evidence.md`:** every bullet links to the implementing file or test. It keeps "Not deployed" and the failed citation visible. No invented scale, savings or production claims.
- **Screenshots are not in the Git README.** Codex deliberately kept the PNGs out because `docs/assets/*.png` is an unclassified path for the gate. The illustrated README and the captures exist in the release package. Adding them is optional but valuable for recruiters. It needs a one-line classification of `docs/assets/*.png` as a presentation path; that is an Option D policy edit, so it is an owner choice in the prompt.
- **Minor, non-blocking:** the repository includes internal process files (`CODEX_INSTRUCTIONS.md`, `TASKS.md`, `review/`, a very long STATUS.md). They document the review discipline; keeping them is the owner's choice. There is no `LICENSE`, which means all rights reserved; also the owner's choice.

## 2. Evaluation integrity

- **Gate at `49eb35f`:** exit 0. "Tier 1 passed. Reused eval/reports/v2/attempt-02… citations 5/6 (fail)… The original gate for v2 attempt 02 failed."
- **Fingerprint:** `model_fingerprint(84f3de6) == model_fingerprint(49eb35f)` gives `True` (`d6264e5c…f368`).
- **Release and replay tests:** 13 passed, 3 skipped. Two skips are the opt-in screenshot-bundle checks and one is the hosted smoke test.
- **Frozen data:** `git diff --exit-code 7c6c5e1 49eb35f` is clean for `eval/reports`, `eval/baseline.json`, labels, cases, datasets, scenarios and the holdout. The ledger upper charge is still $0.101391625.
- **Disclosure:** `eval/POLICY.md` and the README preserve attempt 02's original failure and the case 03, 19 and 96 limitations.
- **API:** `/demo/context` no longer returns single-run `metrics`, and the hosted test asserts that.

## 3. Security and publication readiness

| Check | Result |
|---|---|
| Credentials | **None.** I scanned all 49 commits (all refs) for OpenAI, AWS, GitHub and Slack tokens, private keys and password-bearing Postgres URLs. The only hit is the deliberate fake `sk-injected-test-secret` in the prompt-injection test. `.env` is ignored, and `.env.example` has blank secrets. |
| Personal data: **author email** | Every commit's author is a personal Gmail address. It becomes public on push. **Rewriting history is not recommended:** it changes every SHA, and the evidence chain depends on exact SHAs (`HISTORICAL_REVIEW = 5c512ac`, the report revisions and the fingerprint ancestry). Rewriting would invalidate the reviewed evaluation evidence. → **Owner acknowledgment (P2).** Optionally use a GitHub noreply address for future commits. |
| Local machine paths | STATUS.md (175 lines at HEAD, present in 47 commits) and the frozen `eval/reports/attempt-01/runner-error.txt` contain `C:\Users\<Windows user>\…` paths. They reveal only the Windows username and folder layout. The report file is protected evidence, so it must not be edited. → **Owner acknowledgment (P2).** Low sensitivity. |
| Employer and confidential data | **None.** The only external name is "PropIntel", the owner's own deferred portfolio project. |
| Private interview preparation | **Excluded.** It lives in `outputs/PR08-private-interview/`, outside the repository and the review package. Nothing interview-related is tracked. |
| GitHub Actions on push | The workflow triggers only on `pull_request` and `workflow_dispatch`. A push to `main` runs nothing. The live job needs a protected environment and secret; **do not add an OpenAI secret to GitHub**. |
| Demo restrictions | Hosted startup refuses anything but v2 replay. Recorded views cannot create or approve actions. Sessions are server-issued, `HttpOnly` cookies. Recovery is session- and incident-scoped with stale checks, and hosted recovery is simulated. Budget reservations are atomic. No key means no live model. |
| `/docs` policy | Hidden in hosted mode and available in native development. Endpoint authorization does not depend on it being hidden. |
| Operational exposure | `/health` returns only `{"app","database"}` status. The image excludes eval data, reviews, tests, `.env` and Airflow. The CSP, `nosniff` and `no-referrer` headers are set. |

## 4. Deployment readiness (Render + Neon), checked against the official documentation

| Fact (source) | Implication |
|---|---|
| Render Free: 0.1 CPU / 512 MB RAM. 750 free instance hours per workspace per month. Spins down after 15 idle minutes, with about a 1-minute spin-up. No SSH or shell. Rollback only to the two most recent deploys. Outbound bandwidth counts against the Hobby workspace's 5 GB per month, then $0.15/GB ([free](https://render.com/docs/free), [pricing](https://render.com/pricing)) | $0 is feasible. Expect cold starts. **0.1 CPU is low for spawning a Python MCP subprocess per evidence request** (`/demo/details` has a 20 s timeout), so this must be measured locally under the same limits before deployment (step D2). |
| Default `PORT` is 10000; bind to `0.0.0.0`; Render usually detects another port ([web services](https://render.com/docs/web-services)) | The image binds 8000, so set `PORT=8000` as documented. |
| Render terminates TLS, forwards over HTTP and redirects HTTP to HTTPS (same source). Uvicorn trusts proxy headers only from 127.0.0.1 and ::1 by default; `*` trusts all ([Uvicorn settings](https://uvicorn.dev/settings/)) | **H1:** set `FORWARDED_ALLOW_IPS=*` on the service. The forwarded-protocol header name is not stated on Render's page, so the hosted test must confirm `Secure`. |
| A prebuilt image must be linux/amd64; private registries need credentials ([image deploys](https://render.com/docs/deploying-an-image)) | Simplest route after publication: build from the public GitHub repo's Dockerfile, with auto-deploy **off** and a manual deploy of the reviewed commit. |
| Neon Free: 100 CU-hours per project, 1 GB per project, scale to zero after 5 minutes, restart "typically within a few hundred milliseconds". Launch plan is pay-as-you-go at $0.106/CU-hour ([plans](https://neon.com/docs/introduction/plans), [pricing](https://neon.com/pricing)) | $0 for this demo. Do not upgrade. |
| Neon supports `require`, `verify-ca` and `verify-full`, and recommends `verify-full`, which needs a root certificate path ([secure connections](https://neon.com/docs/connect/connect-securely)) | Use `sslmode=verify-full&sslrootcert=system` (libpq 16+; psycopg 3.3.3 binary ships a recent libpq). If the connection fails, fall back to Neon's default `sslmode=require&channel_binding=require` and record which was used. |
| Recorded-only needs no OpenAI key | Confirmed in code. Leave `OPENAI_API_KEY` and both USD caps unset, so `live_available` is false and the page shows the recorded fallback. |

**Verified locally:** Docker build, health, image isolation, hidden docs in hosted mode, recorded v2 context, the browser flow, session isolation, caps and recovery controls.

**Only a real deployment can verify:**
- HTTPS and redirect behavior
- the `Secure` cookie through Render's proxy
- cold-start and spin-down behavior on 0.1 CPU
- Neon TLS and scale-to-zero
- actual bandwidth and hours usage
- rollback

## 5. Final verification

- **The five opt-in skips are justified:**
  - `test_airflow_live` ×2 and `test_recovery_live` ×1 need the disposable sandbox. They passed in the PR07 runs, and the Airflow code is unchanged since then.
  - `test_mcp` live parity ×1 (`PR03_LIVE`) passed in PR07.
  - The `test_release` hosted smoke test ×1 can only run after deployment.
  - The screenshot-bundle checks skip in my run because the bundle environment variable was not set. Codex's run set it.
- **PR08 code changes are minimal and safe:** `openapi_url=None` in hosted mode, removal of `metrics` from `/demo/context`, and a CSS fix for the rail background. No model-path change; the fingerprint is unchanged.
- **No material regressions found.**

## Final publication and deployment prompt for Codex

> **Precondition:** the owner has written, in chat, separate authorizations for (A) the PR08 merge, (B) GitHub publication and (C) the Render and Neon deployment. Do only the parts authorized. **No paid model calls, no purchases or paid plans, no OpenAI key in any hosted or GitHub setting.** Never enter passwords or tokens. The owner performs every account and dashboard step marked **OWNER**.
>
> ### A. Record CP3 and merge PR08 (authorized by the owner on GO)
> ```powershell
> git switch feat/pr-release-docs
> git add review/CP3-release-review.md STATUS.md   # STATUS: PR08 Done/Verified Y (local); CP3 decisions quoted
> git commit -m "Record CP3 release review and decisions"
> python -m eval.gate
> git switch main
> git merge --ff-only feat/pr-release-docs
> git rev-parse HEAD
> ```
> The gate must exit 0 with the attempt-02 reuse line. Record the new `main` SHA in STATUS.md on `main` (record-only commit).
>
> ### B. Publication (only after owner authorization B)
> 1. **P1, pre-push:**
>    - Replace the root `DEPLOYMENT.md` content with a short note: "Superseded by docs/deployment.md (recorded-only release). Retained planning history is in Git."
>    - Run `python -m pytest -q tests/test_release.py` and `python -m eval.gate`.
>    - Commit.
> 2. **Optional screenshots (only if the owner explicitly approves this Option D classification edit):**
>    - In `eval/fingerprint.py`, `tier_one_path`, add `re.fullmatch(r"docs/assets/[a-zA-Z0-9_-]+\.png", path)`.
>    - In `tests/test_eval.py`, assert that `docs/assets/x.png` is tier one and that `docs/assets/x.py` and `docs/x.png` are not.
>    - Copy the two reviewed PNGs and the illustrated README image block from the release package into `docs/assets/` and README.
>    - Run the full suite and `python -m eval.gate` (reuse must still pass), then commit.
> 3. **Pre-push checks:**
>    - Clean tree.
>    - Full `python -m pytest -q` (opt-in skips only).
>    - `python -m eval.gate`.
>    - Re-run the history secret scan (`git grep -I -E "sk-[A-Za-z0-9_-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY|postgres(ql)?://[^:@/ ]+:[^@/ ]{6,}@" $(git rev-list --all)`): only the fake test key may appear.
>    - Confirm that `.env` and `outputs/PR08-private-interview` are not tracked.
> 4. **OWNER:**
>    - Confirm in chat that the personal author email and local Windows paths in history are acceptable to publish (P2).
>    - Create an **empty** public GitHub repository named `pipeline-rescue`, with no README, license or `.gitignore`.
>    - Do not add Actions secrets.
> 5. **Push `main` only:**
>    ```powershell
>    git remote add origin https://github.com/<owner>/pipeline-rescue.git
>    git push -u origin main
>    ```
> 6. **Verify on GitHub:**
>    - the README renders, including the Mermaid diagram
>    - relative links resolve
>    - no workflow run started
>    - the commit SHA matches local `main`
>
>    Record the URL and SHA in STATUS.md.
> 7. **Rollback:** the OWNER sets the repository to private, or deletes it, in GitHub Settings. No secrets are involved.
>
> ### C. Recorded-only deployment (only after owner authorization C; requires the public repository from B)
> - **Cost:** $0 on Render Free (750 instance hours per workspace per month, 5 GB outbound per month on Hobby, then $0.15/GB) and Neon Free (100 CU-hours, 1 GB). OpenAI: $0, because there is no key. If either provider requires a paid plan or payment method, **stop** and ask the owner.
>
> 1. **D1, OWNER:**
>    - Create a Neon Free project `pipeline-rescue-demo` in the region nearest the planned Render region, and copy the **direct** (non-pooled) connection string.
>    - Create a Render Hobby workspace.
>    - Connect GitHub with access to `pipeline-rescue` only.
> 2. **D2, local low-resource preflight:**
>    ```powershell
>    docker compose up -d --build --wait
>    docker update --cpus 0.1 --memory 512m --memory-swap 512m $(docker compose ps -q app)
>    curl.exe --fail http://127.0.0.1:8000/health   # use your DEMO_PORT if set
>    ```
>    - Then run the browser and API checks against `PIPELINE_RESCUE_UI_URL=http://127.0.0.1:8000`, and time `/demo/details` and `/demo/recorded` for 3 incidents.
>    - If any evidence load exceeds 15 s or the container is OOM-killed, **stop and report**. Do not deploy.
>    - Restore the container afterwards (`docker compose up -d --force-recreate app`).
> 3. **D3, OWNER in Render** (Codex supplies values, never secrets in chat):
>    - New Web Service from the `pipeline-rescue` repo. Runtime **Docker**. Instance **Free**. Region near Neon. **Auto-Deploy: Off.** Health check path `/health`.
>    - Environment:
>      - `PORT=8000`
>      - `FORWARDED_ALLOW_IPS=*` **(H1)**
>      - `DATABASE_URL=<Neon direct string with sslmode=verify-full&sslrootcert=system>`, entered by the owner as a secret
>    - Do **not** set `OPENAI_API_KEY`, `PIPELINE_RESCUE_DEMO_SESSION_USD` or `PIPELINE_RESCUE_DEMO_DAILY_USD`. The image already sets `PIPELINE_RESCUE_HOSTED=1`, `PIPELINE_RESCUE_ADAPTER=replay` and `PIPELINE_RESCUE_DATASET=v2`.
>    - Manually deploy the exact reviewed `main` SHA.
>    - If the deploy logs show a TLS or certificate error from `python -m app.db`, the owner switches `DATABASE_URL` to Neon's default `sslmode=require&channel_binding=require` and redeploys. Record which mode was used.
> 4. **D4, verify:**
>    ```powershell
>    $env:DEMO_BASE_URL = "https://<service>.onrender.com"
>    python -m pytest -q tests/test_release.py -m hosted
>    ```
>    - It must pass: HTTPS, health app and database ready, hidden docs, a **`Secure; HttpOnly; SameSite=Strict`** cookie, v2 replay, no `metrics`, `live_available` false, and a recorded diagnosis.
>    - Then do a manual desktop and mobile browser check: incident, recorded provenance label, read-only recovery, and no secrets in responses or headers.
>    - Check a cold start: wait more than 15 minutes, reload, and note the spin-up time.
>    - Confirm the deployed commit in Render equals the reviewed SHA.
>    - **If any check fails, especially `Secure`: suspend the service, do not share the URL, and report.**
> 5. **Record:** add the URL, UTC time, deployed SHA, TLS mode, test output and screenshots to STATUS.md. Update the README status line from "Not deployed" to "Recorded demo deployed at <URL> on <date> (synthetic data, no live model)" only after D4 passes. Update `docs/resume-evidence.md` the same way. Then run `python -m eval.gate` and the release tests, commit, and push `main` (covered by authorization B).
> 6. **Rollback and teardown:**
>    - **Bad deploy:** in Render, roll back to the previous deploy (Free keeps the two most recent), or **Suspend** the service.
>    - **Database:** the data is synthetic and the schema initializes on start. To reset, the owner deletes and recreates the Neon branch or project.
>    - **Teardown:** the OWNER deletes the Render service and the Neon project, then confirms there are no billable resources.
>
> **Report back:** the merge SHA, the GitHub URL and SHA, the D2 timings, the deployed URL and SHA, and the D4 output. Claude confirms the hosted result before the link is shared with recruiters.
