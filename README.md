# cicd-demo-app

A CI/CD pipeline failure debugging demo for DrDroid. One repo, four failure
scenarios, end-to-end walkthrough.

The goal: show that DrDroid turns a red X in GitHub Actions into a
root-caused, evidence-backed answer in under a minute — across the four
most common categories of CI failure (real bug, flake, config drift,
secret issue).

## How it works

```
┌─────────────────┐       ┌─────────────────────────┐
│ GitHub Actions  │  ───> │ DrDroid alert ingest    │
│  workflow fails │       │ (playbooks.drdroid.io)  │
└─────────────────┘       └────────────┬────────────┘
                                       │
                                       v
                          ┌─────────────────────────┐
                          │ Alert lands in Alerts   │
                          │ page + #ci-alerts Slack │
                          └────────────┬────────────┘
                                       │
                          Click "Run Investigation"
                                       │
                                       v
                          ┌─────────────────────────┐
                          │ Agent pulls logs,       │
                          │ commits, PR context via │
                          │ GitHub integration →    │
                          │ posts root cause        │
                          └─────────────────────────┘
```

A failed workflow in this repo fires a `curl` from the `notify-drdroid`
job to DrDroid's alert ingest endpoint. The alert appears in the DrDroid
dashboard and in the Slack channel where the DrDroid bot is installed.
You (or the agent, via a rule) trigger an investigation, and the agent
uses its GitHub integration to pull the run's logs and the commit diff
to produce a verdict.

## What's in here

```
cicd-demo-app/
├── app/                          Flask checkout service (the code under test)
├── tests/                        pytest suite
├── .github/workflows/
│   ├── ci.yml                    Main pipeline + notify-drdroid step
│   ├── shared-build.yml          Reusable template (Scenario 3 target)
│   └── pipeline-{a,b,c}.yml      Three pipelines using the template
├── scripts/
│   ├── apply-scenario.sh         One command to set up each scenario
│   ├── seed-flaky-history.sh     Build 30 runs of history for Scenario 2
│   └── scenario-*.patch          Diffs for each scenario
└── docs/
    ├── RECORDING.md              Recording-day runbook
    └── VOICE-OVER.md             Voice-over script
```

## Prerequisites

- A fresh GitHub repo (throwaway account or org — keeps history clean).
- `gh` CLI authenticated (`gh auth login`).
- A DrDroid account at [aiops.drdroid.io](https://aiops.drdroid.io).
- A Slack workspace for the alerts channel.

## DrDroid setup (one-time, 10 minutes)

Following the [DrDroid Quickstart](https://docs.drdroid.io/getting-started/quickstart):

**1. Get your API token**

Sign in to [aiops.drdroid.io](https://aiops.drdroid.io), go to the **API
Keys** section, generate a token. Save it — you'll put it in the repo
secrets in a minute.

**2. Install the Slack app**

In DrDroid dashboard, install the Slack app to your workspace. Invite
`@DrDroid` to your `#ci-alerts` channel (or whatever name you use).
Alerts that land in DrDroid will show up here.

**3. Connect the GitHub integration**

In DrDroid **Integrations**, add GitHub. Grant it read access to the
`cicd-demo-app` repo. This is what lets the agent pull workflow logs,
commits, and PR context when it investigates.

**4. Index Assets**

On the Integrations page, click **Index Assets**. DrDroid builds its
internal map of your repo and services. Wait for indexing to finish.

## Repo setup

```bash
# 1. Push the demo code to a fresh repo
git init
git add .
git commit -m "initial: cicd demo app baseline"
gh repo create cicd-demo-app --public --source=. --remote=origin --push

# 2. Add the DrDroid API token as a repo secret
gh secret set DRDROID_API_TOKEN --body "<paste your token>"

# 3. Add a fake deploy token so the deploy stage has something to validate
gh secret set DEPLOY_TOKEN --body "fake-deploy-token-for-demo"
```

Confirm main is green in the Actions tab before running any scenario.

## Running the scenarios

Each is one command:

```bash
./scripts/apply-scenario.sh 1 --push    # Code regression
./scripts/apply-scenario.sh 2 --push    # Flaky test
./scripts/apply-scenario.sh 3 --push    # Config drift
./scripts/apply-scenario.sh 4           # Secret rotation (manual steps)
```

Each creates a `scenario/N-*` branch, applies the right patch, commits,
and pushes. CI goes red within ~30-60 seconds. The `notify-drdroid` step
fires a `curl` to DrDroid's ingest endpoint. The alert lands in the
DrDroid Alerts page and your `#ci-alerts` Slack channel. Click **Run
Investigation** on the alert to watch the agent dig in.

### Scenario 1 — Real code regression

`app/checkout.py`'s `calculate_total` is broken (`+` instead of `*`).
`test_checkout_flow` and three adjacent tests fail with assertion errors.

Expected DrDroid verdict: real regression, points at the bug in
`calculate_total`, pinpoints the diff, NOT a flake.

### Scenario 2 — Flaky test

A timing-based test with ~30% failure rate, no correlation to code
changes. Run `seed-flaky-history.sh` first to build up history.

Expected verdict: flake, ~6 failures in last 30 runs, recommend re-run
+ open a flaky-test ticket. The agent correctly rejects "code change
caused this" because the diff doesn't touch anything the test depends
on.

### Scenario 3 — Config drift

One edit in `shared-build.yml` breaks pipelines A, B, and C at the same
time. None of the three branches touch overlapping code.

Expected verdict: config issue, not code. Pinpoints the shared template
as the common factor across three otherwise unrelated failures.

### Scenario 4 — Secret rotation

Manual: rename `DEPLOY_TOKEN` in repo secrets without updating the
workflow. Deploy step fails on main.

Expected verdict: deploy-stage config issue, references a secret that
doesn't exist, likely rotated.

## Resetting between runs

```bash
# Wipe scenario branches
git push origin --delete scenario/1-code-regression scenario/2-flaky-test scenario/3-config-drift || true
git checkout main
git branch -D scenario/1-code-regression scenario/2-flaky-test scenario/3-config-drift 2>/dev/null || true
```

Clear out old alerts from the DrDroid Alerts page before recording so
only the scenario's alert shows up.

## Recording

See `docs/RECORDING.md` for the shot-by-shot runbook and
`docs/VOICE-OVER.md` for the script.

## Credits

Written for Pratik Mahalle's DrDroid DevRel application task.
