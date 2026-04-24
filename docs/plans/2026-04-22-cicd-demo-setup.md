# CI/CD Demo Setup & Recording Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Get the cicd-demo-app live on GitHub with DrDroid wired in, run all four scenarios end-to-end, and record a clean 6–8 min demo video.

**Architecture:** The app is a Flask checkout service. GitHub Actions runs lint → test → build → deploy. On any failure, a `notify-drdroid` job fires a `curl` to DrDroid's alert ingest. DrDroid pulls GitHub logs + commits via its integration and posts a root-cause verdict. Four scripted scenarios demonstrate four distinct failure types.

**Tech Stack:** Python 3.11, Flask, pytest, ruff, GitHub Actions, Docker, DrDroid (aiops.drdroid.io), Slack, `gh` CLI, OBS/Loom.

---

## CRITICAL BUG TO FIX FIRST

**Scenario 3 will silently not work as written.** Pipelines A, B, and C each hardcode `base_image: python:3.11-slim` in their `with:` block. The scenario-3 patch only changes the `default:` in `shared-build.yml`. Since an explicit `with:` value overrides any default, the three pipelines will keep using `python:3.11-slim` and stay green — the scenario produces no failures at all.

**Fix (Task 1 below):** Remove the `base_image:` input from all three pipeline files so they fall through to the default in `shared-build.yml`. They still work on main (default is still `python:3.11-slim`), and when scenario 3 changes that default to `python:3.99-nonexistent`, all three break. That's the "one change in the template, three pipelines die" moment the demo needs.

---

## Task 1: Fix scenario 3 — remove hardcoded base_image from pipelines A/B/C

**Files:**
- Modify: `.github/workflows/pipeline-a.yml`
- Modify: `.github/workflows/pipeline-b.yml`
- Modify: `.github/workflows/pipeline-c.yml`

**Step 1: Edit pipeline-a.yml**

Remove the `with:` block entirely so the pipeline uses the shared template's default image.

Before:
```yaml
jobs:
  call-shared:
    uses: ./.github/workflows/shared-build.yml
    with:
      base_image: python:3.11-slim
```

After:
```yaml
jobs:
  call-shared:
    uses: ./.github/workflows/shared-build.yml
```

Apply the same change to `pipeline-b.yml` and `pipeline-c.yml` — identical edit.

**Step 2: Verify the change doesn't break main**

After editing, confirm the shared-build.yml default is still `python:3.11-slim` (line 13). This change is safe — the pipelines previously passed the same value that the default already provides.

**Step 3: Verify scenario-3 patch still applies cleanly**

Run a dry-check of the patch against the working tree:
```bash
cd "cicd-demo-app 2"
git apply --check scripts/scenario-3-config-drift.patch
```
Expected: no output (patch applies cleanly). The patch only touches `shared-build.yml`, which we haven't changed.

**Step 4: Commit**
```bash
git add .github/workflows/pipeline-a.yml .github/workflows/pipeline-b.yml .github/workflows/pipeline-c.yml
git commit -m "fix: remove hardcoded base_image from pipelines so shared template default takes effect"
```

---

## Task 2: Initialize the git repo and push to GitHub

**Prerequisites:**
- `gh` CLI installed and authenticated (`gh auth status` should show a logged-in account)
- Use a throwaway account or personal org — keeps run history clean

**Step 1: Initialize git and make the initial commit**
```bash
cd "cicd-demo-app 2"
git init
git add .
git commit -m "initial: cicd demo app baseline"
```

If a git repo already exists (check `git status`), skip `git init`.

**Step 2: Create the GitHub repo and push**
```bash
gh repo create cicd-demo-app --public --source=. --remote=origin --push
```

Expected: repo created, `main` pushed, GitHub Actions triggers immediately.

**Step 3: Watch the first CI run**

Open the Actions tab in the browser. All five jobs (Lint, Test, Build Image, Deploy dry-run, and the `notify-drdroid` job — which should be skipped on success) should turn green. This confirms the baseline is clean before any scenario runs.

Expected time: ~2–3 minutes for the full run.

**Step 4: Verify notify-drdroid is skipped (not failed)**

In the Actions run, the `notify-drdroid` job should show as "skipped" (grey), not failed. It only runs `if: failure()`.

---

## Task 3: Add repo secrets

**Step 1: Add the DrDroid API token**

In the DrDroid dashboard (aiops.drdroid.io), go to API Keys, generate a token. Then:
```bash
gh secret set DRDROID_API_TOKEN --body "<paste your token here>"
```

**Step 2: Add the fake deploy token**
```bash
gh secret set DEPLOY_TOKEN --body "fake-deploy-token-for-demo"
```

**Step 3: Verify both secrets exist**
```bash
gh secret list
```
Expected output shows both `DRDROID_API_TOKEN` and `DEPLOY_TOKEN`.

**Step 4: Smoke-test the DrDroid ingest endpoint**

Send a test curl directly (replace `<TOKEN>` with your actual token):
```bash
curl --fail-with-body -X POST \
  "https://playbooks.drdroid.io/alert-middleware/webhooks/alert/ingest" \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"alert_title":"test alert","alert_message":"token check","severity":"info","timestamp":"2026-04-22T00:00:00Z","source":"manual_test","tags":{},"metadata":{}}'
```

Expected: HTTP 200 and a test alert appears in the DrDroid Alerts page. Dismiss it immediately.

---

## Task 4: Set up DrDroid integrations (one-time, ~10 minutes)

These steps happen in the DrDroid UI, not the terminal.

**Step 1: Install the Slack app**

In the DrDroid dashboard → Integrations → Slack:
- Click "Install Slack App"
- Authorize it to your workspace
- Invite `@DrDroid` to your `#ci-alerts` channel (or create the channel first)
- Send a test message in the channel to confirm the bot is present

**Step 2: Connect the GitHub integration**

In the DrDroid dashboard → Integrations → GitHub:
- Click "Connect GitHub"
- Authorize it and grant read access to `cicd-demo-app`
- This is what lets the agent pull workflow logs, diffs, and commit history during investigation

**Step 3: Index Assets**

In the DrDroid dashboard → Integrations → click **Index Assets**.
Wait for indexing to finish (usually 1–3 minutes). A progress indicator or completion message will appear.

**Step 4: Verify the full loop works**

Trigger a failing run manually to confirm alert → Slack → investigation works end-to-end:
```bash
# Create a quick throwaway failure
git checkout -b test/alert-check
git commit --allow-empty -m "test: trigger CI to verify DrDroid alert loop"
git push -u origin test/alert-check
```

Wait for CI to run. If any job fails (it shouldn't on a clean push), the `notify-drdroid` job fires. Even if it succeeds, you'll see the workflow ran. Clean up:
```bash
git push origin --delete test/alert-check
git checkout main
git branch -D test/alert-check
```

If you want to force a failure to test the alert loop before any scenario, temporarily apply scenario 1 locally, push, verify the alert lands in DrDroid and Slack, then delete the branch.

---

## Task 5: Seed flaky run history for Scenario 2

Scenario 2's verdict depends on DrDroid seeing "6 of last 30 runs failed" — that history has to actually exist.

**Step 1: Apply and push the scenario 2 branch**
```bash
./scripts/apply-scenario.sh 2 --push
```

Wait for it to appear in GitHub Actions before proceeding.

**Step 2: Seed 30 runs**
```bash
./scripts/seed-flaky-history.sh 30
```

This fires `gh workflow run ci.yml --ref scenario/2-flaky-test` 30 times with 3-second gaps. Total time: ~90 seconds to trigger + ~10 minutes for all runs to complete.

**Step 3: Verify the failure count**

After all runs complete:
```bash
gh run list --workflow=ci.yml --branch=scenario/2-flaky-test --limit=30
```

Count the failures. Expect 6–10 failures out of 30 (the test fails ~30% of the time). If you got fewer than 5 failures, run 10 more:
```bash
./scripts/seed-flaky-history.sh 10
```

**Step 4: Keep this branch alive — do not delete it before recording**

The run history is attached to the branch. Do not delete `scenario/2-flaky-test` between now and the recording.

---

## Task 6: Dry-run all four scenarios

Run every scenario once from scratch — not for the recording, just to confirm the full loop works and DrDroid gives the expected verdicts.

### Scenario 1 — Code regression

```bash
./scripts/apply-scenario.sh 1 --push
```

Wait ~40s for CI to go red. Check DrDroid Alerts — the alert should appear. Click **Run Investigation**.

Expected verdict: real regression in `calculate_total`, points to `+` instead of `*`, cites `test_checkout_flow` and adjacent tests, says NOT a flake.

**Reset after:**
```bash
git push origin --delete scenario/1-code-regression
git checkout main
git branch -D scenario/1-code-regression
```

### Scenario 2 — Flaky test

The branch already exists from Task 5. No need to re-apply. Just trigger one more run:
```bash
gh workflow run ci.yml --ref scenario/2-flaky-test
```

Wait for it to complete (may pass or fail — flaky). If it passes, try again. When it fails, click **Run Investigation**.

Expected verdict: flake, ~6 failures in last 30 runs, no code correlation, re-run recommended.

### Scenario 3 — Config drift

```bash
./scripts/apply-scenario.sh 3 --push
```

Wait ~60s. Watch GitHub Actions — all three pipelines (Pipeline A, B, C) should go red.

Expected: Three alerts stack up in DrDroid. Click Run Investigation on any one. Verdict: common factor is `shared-build.yml`, one config change, not three bugs.

**Reset after:**
```bash
git push origin --delete scenario/3-config-drift
git checkout main
git branch -D scenario/3-config-drift
```

### Scenario 4 — Secret rotation

Follow the manual steps:
1. GitHub repo → Settings → Secrets and variables → Actions
2. Rename `DEPLOY_TOKEN` to `DEPLOY_TOKEN_V2`
3. Push an empty commit to main:
   ```bash
   git commit --allow-empty -m "trigger deploy check"
   git push
   ```

Wait for the pipeline. Lint, Test, Build pass. Deploy fails with "DEPLOY_TOKEN not set."

Expected DrDroid verdict: deploy stage config issue, secret `DEPLOY_TOKEN` is empty, likely renamed/rotated.

**Reset after:** Rename `DEPLOY_TOKEN_V2` back to `DEPLOY_TOKEN` in repo secrets. Push another empty commit to confirm main is green again.

---

## Task 7: Pre-recording checklist

Run this top-to-bottom on recording day.

**Environment:**
- [ ] Clean desktop, all unrelated apps closed
- [ ] `clear && history -c` in terminal, font bumped, dark theme
- [ ] Browser: new profile, no extensions, no bookmarks bar
- [ ] Four tabs open: GitHub Actions, Slack (#ci-alerts), DrDroid Alerts, blank
- [ ] Phone on silent, laptop on DND, all notifications off

**State of the demo system:**
- [ ] `gh run list --workflow=ci.yml --branch=main --limit=1` — last run is green
- [ ] DrDroid Alerts page: old alerts dismissed, page empty
- [ ] Slack #ci-alerts: messages cleared
- [ ] scenario/2-flaky-test branch exists with 30 runs of history
- [ ] scenario/1-code-regression and scenario/3-config-drift branches deleted (clean slate)
- [ ] DEPLOY_TOKEN secret exists (not renamed)
- [ ] DrDroid GitHub + Slack integrations both connected and green

**Sanity check:**
```bash
gh secret list          # shows DRDROID_API_TOKEN and DEPLOY_TOKEN
gh run list --limit=1   # last run green
gh branch list --all | grep scenario  # only scenario/2-flaky-test should exist
```

---

## Task 8: Record the demo

Follow `docs/RECORDING.md` exactly. Segment order:

| # | Segment | Duration | Key moment |
|---|---------|----------|------------|
| 1 | The pain (scroll 2000 log lines) | 0:30 | No narration. Let the scroll speak. |
| 2 | Pitch | 0:25 | Terminal + DrDroid integrations page |
| 3 | Scenario 1 — code regression | 1:45 | `apply-scenario.sh 1 --push` → alert → verdict |
| 4 | Scenario 3 — config drift | 1:45 | `apply-scenario.sh 3 --push` → 3 red X → correlation verdict |
| 5 | Scenario 2 — flaky test | 1:00 | `apply-scenario.sh 2 --push` (or trigger run) → flake verdict |
| 6 | Wrap + setup snippets | 0:40 | ci.yml notify step + DrDroid integrations page |

**Do two full dry-runs of the recording before hitting record.**

**Voice-over:** record separately from screen capture, lay it on in editing. Script is in `docs/VOICE-OVER.md`.

**Editing rules (from RECORDING.md):**
- Cut any wait > 10 seconds (speed up 2x–4x or use a visible cut)
- No title cards, no intro screens
- No stock music
- Generate subtitles, hand-correct technical terms

---

## Scenario execution order for recording

Record in this order for narrative flow: Scenario 1 → Scenario 3 → Scenario 2.  
Scenario 4 (secret rotation) is the fourth and is optional — include if time allows, skip if total runtime is already at 7 minutes. The RECORDING.md plan does not include scenario 4 in the main cut.

**Between each scenario on recording day:**
```bash
# Reset after scenario 1
git push origin --delete scenario/1-code-regression
git checkout main && git branch -D scenario/1-code-regression

# Reset after scenario 3
git push origin --delete scenario/3-config-drift  
git checkout main && git branch -D scenario/3-config-drift

# Dismiss old alerts in DrDroid between scenarios
```

---

## Likely failure modes and mitigations

| Problem | Likely cause | Fix |
|---------|-------------|-----|
| Scenario 3 pipelines stay green | base_image still hardcoded in pipeline A/B/C | Task 1 above fixes this |
| Alert never lands in DrDroid | DRDROID_API_TOKEN secret wrong or expired | Check `notify-drdroid` step log — curl response will show 401 or 400 |
| DrDroid verdict is vague | GitHub integration not connected or indexing incomplete | Re-connect GitHub integration, re-run Index Assets |
| Scenario 2 classified as "real bug" not flake | Not enough run history | Seed more runs (another 20 via `seed-flaky-history.sh 20`) |
| Slack channel gets no alert | @DrDroid bot not in #ci-alerts | `/invite @DrDroid` in the channel |
| CI queue delay >5 min | GitHub Actions congestion | Fine — cut the wait in editing |
