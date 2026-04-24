#!/usr/bin/env bash
# apply-scenario.sh N — applies scenario N on a fresh branch from main.
# Usage: ./scripts/apply-scenario.sh 1 [--push]

set -euo pipefail

SCENARIO="${1:-}"
PUSH_FLAG="${2:-}"

if [[ -z "$SCENARIO" ]]; then
  echo "Usage: $0 <1|2|3|4> [--push]"
  echo ""
  echo "  1 — Code regression (breaks test_checkout_flow)"
  echo "  2 — Flaky test (breaks ~30% of the time)"
  echo "  3 — Config drift (breaks pipelines A, B, C via shared template)"
  echo "  4 — Secret rotation (manual steps, no patch)"
  exit 1
fi

case "$SCENARIO" in
  1)
    BRANCH="scenario/1-code-regression"
    PATCH="scripts/scenario-1-code-regression.patch"
    MSG="fix: optimize subtotal calculation in checkout"
    ;;
  2)
    BRANCH="scenario/2-flaky-test"
    PATCH="scripts/scenario-2-flaky-test.patch"
    MSG="test: add timing assertion for checkout latency"
    ;;
  3)
    BRANCH="scenario/3-config-drift"
    PATCH="scripts/scenario-3-config-drift.patch"
    MSG="ci: bump shared build template base image"
    ;;
  4)
    echo "Scenario 4 is manual. Steps:"
    echo ""
    echo "  1. GitHub repo -> Settings -> Secrets and variables -> Actions"
    echo "  2. Rename DEPLOY_TOKEN to DEPLOY_TOKEN_V2 (or delete it)"
    echo "  3. git commit --allow-empty -m 'trigger deploy' && git push"
    echo "  4. Deploy stage will fail on main with an empty DEPLOY_TOKEN"
    exit 0
    ;;
  *)
    echo "Unknown scenario: $SCENARIO"
    exit 1
    ;;
esac

echo "==> Creating branch $BRANCH from main"
git checkout main
git pull --ff-only origin main 2>/dev/null || true
git checkout -B "$BRANCH"

echo "==> Applying patch $PATCH"
git apply "$PATCH"

echo "==> Committing"
git add -A
git commit -m "$MSG"

if [[ "$PUSH_FLAG" == "--push" ]]; then
  echo "==> Pushing $BRANCH"
  git push -u origin "$BRANCH" --force
  echo ""
  echo "Done. Watch GitHub Actions for the red X."
else
  echo ""
  echo "Branch ready locally. Re-run with --push to trigger CI."
fi
