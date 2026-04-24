# Recording Runbook

Everything you need on the day of the record. Read it top to bottom before
starting. Run each scenario live twice before hitting record.

## Target

- Length: 6–8 minutes
- Resolution: 1920×1080, 30fps
- Tool: OBS (free) or Loom if you want one-click
- Audio: record voice-over separately, lay it on the screen capture in edit
- Deliverable: one MP4 for the DrDroid application, plus a second cut for
  YouTube if time permits

## Before you hit record

Pre-flight checklist, ordered. Skip nothing.

1. Clean desktop, close every app that isn't terminal / browser / Slack / OBS.
2. Browser: new profile, no extensions, no bookmarks bar. One window,
   four tabs:
   - GitHub Actions page for `cicd-demo-app`
   - Slack (the `#ci-alerts` channel, DrDroid bot already in channel,
     messages cleared)
   - DrDroid Alerts page (`aiops.drdroid.io/alerts`) with old alerts
     dismissed
   - A blank tab for anything you need to pull up
3. Terminal: clean history (`clear && history -c`), bumped font size, dark
   theme. You use a nice setup already — keep it.
4. DrDroid setup confirmed:
   - API token in the repo's `DRDROID_API_TOKEN` secret
   - Slack app installed, `@DrDroid` bot in `#ci-alerts`
   - GitHub integration connected with read access to `cicd-demo-app`
   - Index Assets has finished
5. Send one test alert via `curl` directly to
   `https://playbooks.drdroid.io/alert-middleware/webhooks/alert/ingest`
   to confirm the token works. Dismiss the test alert before recording.
6. Scenario 2 seeded: flaky history exists (30 runs, ~6 failures).
7. All scenario branches deleted. Main is green. You always start from a
   clean slate.
8. Phone on silent. Laptop on DND. Notifications off everywhere.
9. Do two full dry-runs. Yes, two. CI demos fail live more than any
   other type of demo.

## The cut plan — segment by segment

### Segment 1 — The pain (0:00 – 0:30)

Show the pain without narrating it yet. Viewer should feel it in their body.

**Screen:**
- Open a failed GitHub Actions run (any real one from a public repo —
  kubernetes/kubernetes works).
- Scroll through 2000 lines of logs for 10 seconds. Don't narrate.
- Cut to your terminal.

**Voice-over (record after):**
> CI pipeline just failed. PR's blocked. Release is blocked. Someone on
> the team — probably the PR author, probably on-call — now has to drop
> their actual work, open this log, and figure out what went wrong.
> Could be a real bug, could be a flake, could be a config change
> upstream. Different causes, different fixes, no way to tell from
> scrolling alone. This is every CI failure, every day, in every engineering
> org.

### Segment 2 — The pitch (0:30 – 1:00)

**Screen:**
- Your terminal, clean.
- Maybe a quick shot of `drdroid.io` or the integrations page.

**Voice-over:**
> DrDroid is an AI SRE agent that investigates production issues. I'm
> going to show it on CI/CD failures. When a pipeline fails, GitHub
> Actions fires an alert to DrDroid. The agent has my repo connected,
> so it can pull logs, diffs, and commit history on its own. I click
> one button and get a root-caused answer. Four failure types.
> Same setup, four different verdicts.

### Segment 3 — Scenario 1, code regression (1:00 – 3:00)

The baseline. Push, fail, alert lands, investigate, answer.

**Screen + commands:**

```bash
# Terminal, visible on screen
./scripts/apply-scenario.sh 1 --push
```

Cut to GitHub Actions tab. Wait for the red X on the `test` job
(~30-40s). Click into the failing run, scroll briefly through the log
so the viewer sees the test failures on `test_checkout_flow` and the
other related asserts.

Cut to the DrDroid Alerts page. The alert from the `notify-drdroid`
step should be visible:

> **CI failed: \<you\>/cicd-demo-app (scenario/1-code-regression)**
> severity: warning · source: github_actions

Click into the alert. Hit **Run Investigation**.

Cut to Slack briefly to show the same alert appearing in `#ci-alerts`.

Cut back to the investigation view. When the agent's verdict lands, zoom
in on:
- the root cause line
- the specific diff the agent points at
- the failing assertion it quotes
- the "not a flake" classification

**Voice-over:**
> Quickest path first. I push a broken commit — a bug in the subtotal
> calculation. CI goes red. The alert lands in DrDroid a few seconds
> later — both in the dashboard and the Slack channel where the
> DrDroid bot lives. I click Run Investigation. The agent pulls the
> logs via the GitHub integration, finds the failing assertions, looks
> at the diff, and tells me: real regression, this line in this
> function, caused by this commit. Not a flake. That classification is
> the hard part, and it got it right.

### Segment 4 — Scenario 3, config drift (3:00 – 5:00)

The moment. Viewer should say "wait, what?"

**Screen + commands:**

```bash
./scripts/apply-scenario.sh 3 --push
```

Cut to a split screen: GitHub Actions on the left, DrDroid Alerts page
on the right. Three pipelines go red within about a minute — Pipeline
A, B, C. Three separate alerts stack up in the DrDroid dashboard.

Cut briefly to Slack — three alerts in `#ci-alerts`, same story.

Back to DrDroid. Click into any one of the three alerts. Run
Investigation. When the verdict lands, zoom in on the correlation —
the agent should flag that three pipelines failed in the same window
and all call the same shared template.

Expected output something like:

> "Three pipelines failed within a 2-minute window. Common factor: all
> three call `.github/workflows/shared-build.yml`. That template was
> modified at commit X to reference `python:3.99-nonexistent`. Root
> cause: shared template config change. These pipelines are unrelated
> at the code level — don't debug them individually."

**Voice-over:**
> This one is the demo. I change one line in a shared workflow template
> — the base image — and three unrelated pipelines go red at the same
> time. Three alerts land in DrDroid.
>
> This is the scenario where a human first-responder wastes an hour.
> They'd open pipeline A's logs, dig in, fix nothing, move to B, dig
> in again, fix nothing, realize at pipeline C that the issue isn't in
> any of them. The agent does the correlation in one step. It sees
> three failures in the same window, notices they all pull from the
> same template, notices the template changed just before the
> failures, and tells me the cause is one config edit — not three
> bugs.

### Segment 5 — Scenario 2, flaky test (5:00 – 6:00)

Classification chops. The agent must say "this is a flake, not a bug."

**Screen + commands:**

```bash
./scripts/apply-scenario.sh 2 --push
```

(Assumes you already ran `seed-flaky-history.sh` before recording.)

Wait for the red X. Alert lands in DrDroid. Click Run Investigation.
Zoom in on the "6 of the last 30 runs" history and the "no correlation
with recent diffs" line.

**Voice-over:**
> Different failure type. This test fails about a third of the time —
> pure timing race condition. The agent pulls 30 runs of history,
> counts six failures, notices none of them correlate to code changes
> in the test's code path, and classifies it: flake. Re-run
> recommended, open a flaky-test ticket. That's the right call.
> Without history, this looks identical to a real bug. With history,
> it's obviously noise.

### Segment 6 — Wrap + setup (6:00 – 7:00)

**Screen:**
- Quick shot of the `notify-drdroid` job in `ci.yml`.
- Quick shot of the DrDroid integrations page with GitHub + Slack
  checked.
- Back to your face if you're on webcam, or just the terminal.

**Voice-over:**
> Setup is twenty lines of YAML and two integrations clicked on in the
> DrDroid UI. Workflow failure fires a webhook, DrDroid investigates,
> reply lands in Slack. Repo with everything — the app, the four
> scenarios, the webhook bridge — is linked in the description. If
> you're on-call and tired of debugging CI failures at 2am, try it.

## Shot list (for editing)

Keep each clip short and tight.

| # | Clip | Duration | Notes |
|---|---|---|---|
| 1 | Failed CI logs scroll | 0:10 | No voice. Just the scroll. |
| 2 | Terminal, clean | 0:05 | Transition into voice-over. |
| 3 | Scenario 1 command | 0:05 | `apply-scenario.sh 1 --push` |
| 4 | GitHub Actions red X | 0:10 | Cut around wait time. |
| 5 | DrDroid alert lands | 0:10 | Alert row appears in Alerts page + Slack. |
| 6 | Run Investigation click | 0:05 | Button press. |
| 7 | Agent reply zoomed | 0:30 | The payoff. |
| 8 | Scenario 3 command | 0:05 | The big one. |
| 9 | Split screen: 3 red X, 3 alerts | 0:30 | Speed up 2x if over 30s. |
| 10 | Correlation verdict | 0:45 | Zoom on the common-factor line. |
| 11 | Scenario 2 + flake verdict | 1:00 | |
| 12 | Setup snippets | 0:30 | YAML + DrDroid integrations page. |
| 13 | CTA | 0:15 | |

## Editing rules

- If DrDroid takes longer than 60 seconds to reply, cut the wait. Don't
  doctor the timestamps. Use a visible cut.
- Speed up any waiting shot beyond 10 seconds. 2x is fine, 4x on really
  long waits.
- Don't add stock music. Plain voice-over is better.
- No title cards. No "Introduction" screen. Just jump in.
- Subtitles: generate, then hand-correct technical terms.

## If something goes wrong on the day

- DrDroid investigation gives a vague / wrong verdict: cut that
  scenario, use one of the other two that's in the build.
- GitHub Actions queues for 5+ minutes: fine, cut the wait in edit.
- Alert never lands in DrDroid: check the `notify-drdroid` step log in
  the Actions run. The `curl` response body will tell you if it's a
  401 (token wrong), 400 (schema issue), or 500. Re-check
  `DRDROID_API_TOKEN`.
- DrDroid Alerts page is slow to update: refresh. Alerts usually
  appear within 5 seconds but can take up to 30.
- Slack channel doesn't get the alert: confirm `@DrDroid` bot is
  actually in `#ci-alerts` (invite it again to be sure).
- Investigation takes longer than 60s: cut the wait. Don't doctor
  timestamps, use a visible cut.
- You blow a line in voice-over: retake only that line. Voice is
  recorded separately anyway.
