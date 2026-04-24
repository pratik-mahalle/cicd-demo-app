# Voice-over script

Record each segment as one take. Pause 3 seconds between segments — makes
it easier to cut later. Read naturally, not broadcast. You're showing a
colleague something you built.

Target total: ~6-7 minutes of audio.

---

## Segment 1 — The pain (0:30)

CI pipeline just failed. PR is blocked. Release is blocked. Someone on
the team — probably the PR author, probably the on-call platform engineer
— now has to drop their actual work, open this log, and figure out what
went wrong.

Could be a real bug. Could be a flake. Could be a config change upstream.
Could be a runner running out of disk. Different causes, different fixes,
no way to tell from scrolling alone.

This is every CI failure, every day, in every engineering org.

---

## Segment 2 — The pitch (0:25)

DrDroid is an AI SRE agent that investigates production issues. Today
I'm showing it on CI/CD failures.

Here's the shape. When a pipeline fails, GitHub Actions fires an alert
to DrDroid. The agent has my repo connected, so it can pull logs,
commits, and PR context on its own. I click one button, it digs in,
and I get a root-caused answer.

Four failure types — real bug, flake, config drift, secret issue. Same
setup, four different verdicts.

---

## Segment 3 — Scenario 1, code regression (1:45)

Quickest path first. I push a broken commit. A bug in the subtotal
calculation — someone typed plus when they meant multiply.

CI goes red. Test job fails.

A few seconds later the alert lands in DrDroid — on the Alerts page,
and in the Slack channel where the bot lives. I click Run
Investigation.

The agent pulls the logs via the GitHub integration it already has.
Finds the failing assertions in `test_checkout_flow` and the adjacent
tests. Looks at the diff. Tells me: real regression, this line, this
function, caused by this commit.

Here's the detail that matters. The agent also checks whether these
tests have a history of flaking. They don't — or even if they did, the
diff touches the exact code the tests cover. So the verdict is still:
real bug, not a flake.

That classification is the hard part. Flake or not flake — the first
question any engineer asks, and the one most tools get wrong. The
agent got it right.

---

## Segment 4 — Scenario 3, config drift (1:45)

This one is the demo.

I change one line in a shared workflow template — just bump the base
image. Three unrelated pipelines go red at the same time. Pipeline A,
pipeline B, pipeline C. Different teams, different branches, different
code. Three separate alerts land in DrDroid.

This is the scenario a human first-responder burns an hour on. They
open A's logs, dig in, fix nothing. Open B's logs, dig in, fix
nothing. Realize at C that the issue isn't in any of them.

The agent does it in one step. Click Run Investigation on any of the
three alerts. It sees three failures in the same window. Notices they
all call the same shared template. Notices the template changed right
before the failures. Verdict: one config edit, not three bugs. Don't
debug the pipelines, revert the template.

That's the moment. One pattern, three symptoms, pinpointed.

---

## Segment 5 — Scenario 2, flaky test (1:00)

Different failure type.

This test fails about a third of the time. Pure timing race condition,
nothing to do with the code.

Push, CI goes red, alert lands, click Run Investigation. The agent
pulls 30 runs of history. Counts six failures. Checks whether any of
them correlate to code changes in the test's code path. They don't.
Verdict: flake. Re-run recommended. Open a flaky-test ticket.

Without history, this looks identical to a real bug. With history,
it's obviously noise. The agent has the history, so it makes the right
call.

---

## Segment 6 — Wrap and setup (0:40)

Setup is three things. Grab an API token from DrDroid. Drop it in your
repo secrets. Add twenty lines of YAML to your workflow for the
notify step. That's it on the CI side. On DrDroid, connect the GitHub
integration, add the Slack app to your alerts channel, click Index
Assets.

Failure fires a webhook. Alert lands in DrDroid. Click Run
Investigation. Done.

The repo — app, CI config, all four scenarios — is linked in the
description. Clone it, point it at your DrDroid, and you have this
running in twenty minutes.

If you're on call and tired of debugging CI failures at 2am, give it a try.

---

## Notes for the recording

- Don't rush. Pauses are fine. The viewer is reading logs on screen
  while you talk.
- If you fluff a sentence, don't restart the segment. Pause, say the
  sentence again clean, move on. Cut the fluff in post.
- Breathe at the paragraph breaks. They're placed where air makes sense.
- Warm up. Read segment 1 twice before you record it. Your voice loosens
  up after 30 seconds of talking.
