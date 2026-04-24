#!/usr/bin/env bash
# Seed history for Scenario 2 (flaky test).
#
# DrDroid's flake classification needs real run history. This script
# triggers the flaky pipeline ~30 times so there's a believable
# "6 of last 30 runs failed, no code correlation" signal to show.
#
# Usage: ./scripts/seed-flaky-history.sh [count]

set -euo pipefail

COUNT="${1:-30}"

echo "==> Seeding $COUNT flaky runs via workflow_dispatch"
echo "    (requires gh CLI authenticated)"

if ! command -v gh >/dev/null 2>&1; then
  echo "gh CLI not found. Install from https://cli.github.com/"
  exit 1
fi

# Must be on scenario/2-flaky-test or the workflow will test clean code
CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [[ "$CURRENT_BRANCH" != "scenario/2-flaky-test" ]]; then
  echo "Switch to scenario/2-flaky-test first:"
  echo "  git checkout scenario/2-flaky-test"
  exit 1
fi

for i in $(seq 1 "$COUNT"); do
  echo "Triggering run $i/$COUNT..."
  gh workflow run ci.yml --ref scenario/2-flaky-test
  # Space out so GitHub doesn't rate-limit and runs get distinct timestamps
  sleep 3
done

echo ""
echo "Done. Wait ~10 min for all runs to complete, then check:"
echo "  gh run list --workflow=ci.yml --branch=scenario/2-flaky-test --limit=30"
echo ""
echo "Expected: ~6-10 failures out of 30 (flaky test fires randomly)."
