# CI/CD Demo — On-Prem DrDroid Setup Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Get the cicd-demo-app live on GitHub with on-prem DrDroid wired in via ngrok, run all four failure scenarios end-to-end, and record a clean 6–8 min demo video.

**Architecture:** Flask checkout service → GitHub Actions (lint → test → build → deploy) → on failure, `notify-drdroid` job POSTs to DrDroid via ngrok tunnel → DrDroid on-prem (localhost:3000) investigates using its GitHub integration → posts verdict to Slack. Four scripted scenarios demonstrate four distinct failure root causes.

**Tech Stack:** Python 3.11, Flask, pytest, ruff, GitHub Actions, Docker, DrDroid on-prem (localhost:3000), ngrok (tunnel), Slack, `gh` CLI.

---

## What is already done

- ✅ App code (`app/checkout.py`, `tests/test_checkout.py`)
- ✅ CI/CD workflows (`ci.yml`, `shared-build.yml`, `pipeline-a/b/c.yml`)
- ✅ Scenario patches and scripts (`scripts/`)
- ✅ Documentation (`docs/RECORDING.md`, `docs/VOICE-OVER.md`)
- ✅ Scenario 3 pipeline bug fixed — hardcoded `base_image` removed from pipeline-a/b/c.yml
- ✅ `ci.yml` updated — webhook URL now reads from `DRDROID_BASE_URL` secret (no longer hardcoded to cloud)

---

## Task 1: Start ngrok tunnel to expose on-prem DrDroid

GitHub Actions runs on GitHub's cloud and cannot reach `localhost:3000` directly.
ngrok creates a public HTTPS URL that tunnels to your local DrDroid instance.

**Step 1: Install ngrok (if not already installed)**
```bash
brew install ngrok/ngrok/ngrok
```
Or download from https://ngrok.com/download

**Step 2: Authenticate ngrok (one-time)**
```bash
ngrok config add-authtoken <YOUR_NGROK_TOKEN>
```
Get token from https://dashboard.ngrok.com/auth

**Step 3: Start the tunnel**
```bash
ngrok http 3000
```

Expected output:
```
Forwarding  https://abc123.ngrok.io -> http://localhost:3000
```

**Step 4: Copy the HTTPS forwarding URL**

The URL looks like `https://abc123.ngrok.io` — copy it, you need it for Task 2.

**Important:** ngrok free tier gives a new URL each restart. Keep this terminal open
for the entire demo session. If ngrok restarts, update the `DRDROID_BASE_URL` secret.

**Step 5: Verify DrDroid is reachable via ngrok**
```bash
curl -s https://abc123.ngrok.io/health 2>&1 | head -5
```
Replace `abc123.ngrok.io` with your actual ngrok URL.
Expected: any response from DrDroid (200 OK or a JSON response — not a connection error).

---

## Task 2: Initialize git repo and push to GitHub

**Step 1: Verify gh CLI is authenticated**
```bash
gh auth status
```
Expected: shows a logged-in account. If not: `gh auth login`

**Step 2: Initialize git and make initial commit**
```bash
cd "/Users/pratikmahalle/Downloads/cicd-demo-app 2"
git init
git add .
git commit -m "initial: cicd demo app baseline with on-prem DrDroid integration"
```

**Step 3: Create GitHub repo and push**
```bash
gh repo create cicd-demo-app --public --source=. --remote=origin --push
```
Expected: repo created, `main` pushed, GitHub Actions triggers immediately.

**Step 4: Watch first CI run go green**
```bash
gh run watch
```
All jobs (Lint, Test, Build Image, Deploy dry-run) should pass. `notify-drdroid`
should show as **skipped** (grey) — it only fires on failure.

Expected time: ~2–3 minutes.

---

## Task 3: Add repo secrets

Three secrets required. Replace placeholders with real values.

**Step 1: Add DrDroid API token**
```bash
gh secret set DRDROID_API_TOKEN --body "<your DrDroid API token>"
```
Get this from DrDroid UI → Settings → API Keys.

**Step 2: Add ngrok base URL**
```bash
gh secret set DRDROID_BASE_URL --body "https://abc123.ngrok.io"
```
Replace with your actual ngrok URL from Task 1.

**Step 3: Add fake deploy token**
```bash
gh secret set DEPLOY_TOKEN --body "fake-deploy-token-for-demo"
```

**Step 4: Verify all three secrets exist**
```bash
gh secret list
```
Expected output shows: `DRDROID_API_TOKEN`, `DRDROID_BASE_URL`, `DEPLOY_TOKEN`.

**Step 5: Smoke-test the DrDroid ingest endpoint**
```bash
curl --fail-with-body -X POST \
  "https://abc123.ngrok.io/alert-middleware/webhooks/alert/ingest" \
  -H "Authorization: Bearer <YOUR_DRDROID_API_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"alert_title":"test alert","alert_message":"token check","severity":"info","timestamp":"2026-04-24T00:00:00Z","source":"manual_test","tags":{},"metadata":{}}'
```
Expected: HTTP 200 and a test alert appears in DrDroid Alerts page (localhost:3000/alerts).
Dismiss the test alert immediately.

---

## Task 4: Configure on-prem DrDroid integrations

These steps happen in the DrDroid UI at http://localhost:3000.

**Step 1: Install the Slack app**
- Navigate to: http://localhost:3000 → Integrations → Slack
- Click "Install Slack App" → authorize to your workspace
- Create `#ci-alerts` channel if it doesn't exist
- Invite `@DrDroid` bot to `#ci-alerts` (run `/invite @DrDroid` in the channel)
- Send a test message to confirm the bot is present

**Step 2: Connect GitHub integration**
- Navigate to: http://localhost:3000 → Integrations → GitHub
- Click "Connect GitHub" → authorize, grant read access to `cicd-demo-app`
- This lets the agent pull workflow logs, diffs, and commit history during investigation

**Step 3: Index Assets**
- Navigate to: http://localhost:3000 → Integrations → click **Index Assets**
- Wait for indexing to complete (~1–3 minutes)

**Step 4: Verify end-to-end alert loop**

Force a failure to confirm the full loop works (alert → DrDroid → Slack):
```bash
cd "/Users/pratikmahalle/Downloads/cicd-demo-app 2"
git checkout -b test/alert-check
# Introduce a trivial lint error to fail CI
echo "x=1+1" >> app/checkout.py
git add app/checkout.py
git commit -m "test: verify alert loop"
git push -u origin test/alert-check
```

Wait ~40s for CI to fail. Check:
- DrDroid Alerts page (localhost:3000/alerts) — alert should appear
- `#ci-alerts` Slack channel — bot notification should appear

Click **Run Investigation** in DrDroid and confirm the agent responds.

Clean up:
```bash
git push origin --delete test/alert-check
git checkout main
git branch -D test/alert-check
# Revert the test change
git checkout main -- app/checkout.py
```

---

## Task 5: Seed flaky run history for Scenario 2

Scenario 2's "this is a flake" verdict requires DrDroid to see failure history.
The test fails ~30% of the time — you need ~30 runs to get ~6–10 failures.

**Step 1: Apply and push the scenario 2 branch**
```bash
cd "/Users/pratikmahalle/Downloads/cicd-demo-app 2"
./scripts/apply-scenario.sh 2 --push
```
Wait for it to appear in GitHub Actions before proceeding.

**Step 2: Seed 30 runs**
```bash
./scripts/seed-flaky-history.sh 30
```
This fires 30 workflow runs with 3-second gaps. Total: ~90s to trigger + ~10 min to complete.

**Step 3: Check failure count**
```bash
gh run list --workflow=ci.yml --branch=scenario/2-flaky-test --limit=30
```
Count failures (look for `failure` in the STATUS column).
Target: 5–10 failures. If fewer than 5, run 10 more:
```bash
./scripts/seed-flaky-history.sh 10
```

**Step 4: Do NOT delete this branch before recording**
The run history is tied to the branch. Keep `scenario/2-flaky-test` alive.

---

## Task 6: Dry-run all four scenarios

Run every scenario once to confirm the full loop works. Do NOT record yet.

### Scenario 1 — Code regression

```bash
./scripts/apply-scenario.sh 1 --push
```

Wait ~40s for CI to go red. Open DrDroid Alerts → click **Run Investigation**.

Expected verdict: real regression in `calculate_total`, points to `+` instead of `*`,
cites `test_checkout_flow`, classifies as NOT a flake.

Reset:
```bash
git push origin --delete scenario/1-code-regression
git checkout main && git branch -D scenario/1-code-regression
```

### Scenario 3 — Config drift

```bash
./scripts/apply-scenario.sh 3 --push
```

Wait ~60s. All three pipelines (A, B, C) should go red. Three alerts stack in DrDroid.
Click **Run Investigation** on any one.

Expected verdict: common factor is `shared-build.yml` template change, not three separate bugs.

Reset:
```bash
git push origin --delete scenario/3-config-drift
git checkout main && git branch -D scenario/3-config-drift
```

### Scenario 2 — Flaky test

Branch already exists from Task 5. Trigger one more run:
```bash
gh workflow run ci.yml --ref scenario/2-flaky-test
```

Wait. If it passes, trigger again (flaky ~30%). When it fails → **Run Investigation**.

Expected verdict: flake, ~6 failures in last 30 runs, no code correlation, re-run recommended.

### Scenario 4 — Secret rotation (optional)

1. GitHub repo → Settings → Secrets → Actions → rename `DEPLOY_TOKEN` to `DEPLOY_TOKEN_V2`
2. Push an empty commit to main:
   ```bash
   git commit --allow-empty -m "trigger deploy check"
   git push
   ```
3. Deploy job fails. Run Investigation in DrDroid.

Expected verdict: deploy stage config issue, secret `DEPLOY_TOKEN` is empty/missing.

Reset: rename `DEPLOY_TOKEN_V2` back to `DEPLOY_TOKEN`, push empty commit to confirm main is green.

---

## Task 7: Pre-recording checklist

Run top-to-bottom on recording day. Skip nothing.

**Environment:**
- [ ] Clean desktop, close everything except terminal / browser / Slack / OBS
- [ ] `clear && history -c` in terminal, font bumped, dark theme
- [ ] Browser: new profile, no extensions, no bookmarks bar
- [ ] Four tabs: GitHub Actions, Slack (#ci-alerts), DrDroid Alerts (localhost:3000/alerts), blank
- [ ] Phone silent, laptop DND, all notifications off

**ngrok:**
- [ ] ngrok tunnel running: `ngrok http 3000`
- [ ] `DRDROID_BASE_URL` secret matches current ngrok URL (`gh secret list` to confirm)

**Demo system state:**
- [ ] `gh run list --workflow=ci.yml --branch=main --limit=1` — last run green
- [ ] DrDroid Alerts page: old alerts dismissed, page empty
- [ ] Slack #ci-alerts: messages cleared
- [ ] `scenario/2-flaky-test` branch exists with 30 runs of history
- [ ] `scenario/1-code-regression` and `scenario/3-config-drift` branches deleted
- [ ] `DEPLOY_TOKEN` secret exists (not renamed)
- [ ] DrDroid GitHub + Slack integrations connected and green

**Sanity check commands:**
```bash
gh secret list                    # DRDROID_API_TOKEN, DRDROID_BASE_URL, DEPLOY_TOKEN
gh run list --limit=1             # last run green
gh branch list --all | grep scenario   # only scenario/2-flaky-test
```

---

## Task 8: Record the demo

Follow `docs/RECORDING.md` for segment-by-segment directions.

Recording order: **Scenario 1 → Scenario 3 → Scenario 2** (Scenario 4 optional if < 7 min).

Between scenarios on recording day:
```bash
# After scenario 1
git push origin --delete scenario/1-code-regression
git checkout main && git branch -D scenario/1-code-regression

# After scenario 3
git push origin --delete scenario/3-config-drift
git checkout main && git branch -D scenario/3-config-drift

# Between each scenario: dismiss old alerts in DrDroid UI
```

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|-------------|-----|
| Alert never lands in DrDroid | ngrok stopped or URL changed | Restart `ngrok http 3000`, update `DRDROID_BASE_URL` secret |
| curl returns connection refused via ngrok | DrDroid not running on 3000 | Verify `curl http://localhost:3000/health` works locally |
| 401 from DrDroid ingest | `DRDROID_API_TOKEN` wrong | Re-check token in DrDroid Settings → API Keys |
| Scenario 3 stays green | (Fixed) was hardcoded base_image in pipelines | Already fixed in this branch |
| Scenario 2 classified as bug | Not enough failure history | Seed 20 more runs: `./scripts/seed-flaky-history.sh 20` |
| DrDroid verdict is vague | GitHub integration not connected | Re-connect GitHub integration, re-run Index Assets |
| Slack channel gets no alert | @DrDroid bot not in #ci-alerts | `/invite @DrDroid` in the channel |
| ngrok free URL keeps changing | Free plan limitation | Use ngrok fixed domain (paid) or self-hosted runner |
