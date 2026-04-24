# SCENARIO 4: Secret rotation / deploy-stage failure
#
# Setup:
#   - In repo Settings -> Secrets, rename DEPLOY_TOKEN to DEPLOY_TOKEN_V2
#     (or just delete it). Do NOT update the workflow.
#   - Push to main to trigger the deploy job.
#
# What DrDroid should conclude:
#   - Deploy stage failed, build+test passed
#   - Workflow references ${{ secrets.DEPLOY_TOKEN }} — the variable is empty
#   - Suggests the secret was renamed/removed
#   - Verdict: not a code issue, not a flake — config/secret issue at deploy stage
#
# No patch file needed for this one — it's a live action in repo settings.
# Script: scripts/apply-scenario.sh 4 prints the step-by-step instructions.
