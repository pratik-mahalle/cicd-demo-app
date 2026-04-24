# EKS + Grafana + DrDroid Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Wire the cicd-demo-app to a real EKS deployment, add kube-prometheus-stack + GitHub Actions exporter for CI pipeline observability in Grafana, and connect DrDroid to Grafana so investigation verdicts cite real metrics.

**Architecture:** GitHub Actions builds and pushes to ECR, then deploys to EKS via `kubectl set image`. A GitHub Actions exporter pod inside EKS polls the GitHub API and feeds Prometheus, which Grafana dashboards visualize. DrDroid queries Grafana during investigations.

**Tech Stack:** EKS (eksctl), ECR, GitHub Actions OIDC, kube-prometheus-stack (Helm), github-actions-exporter, Grafana dashboards (ConfigMap-provisioned), kubectl, aws-actions/configure-aws-credentials@v4.

---

## Task 1: Fix scenario 3 — remove hardcoded base_image from pipelines A/B/C

The scenario-3 patch only changes the `default:` in `shared-build.yml`, but pipelines A/B/C currently pass `base_image: python:3.11-slim` explicitly via `with:`, which overrides the default. This means scenario 3 produces no failures. Fix: remove the `with:` block from all three so they use the shared template's default.

**Files:**
- Modify: `.github/workflows/pipeline-a.yml`
- Modify: `.github/workflows/pipeline-b.yml`
- Modify: `.github/workflows/pipeline-c.yml`

**Step 1: Edit pipeline-a.yml**

Replace the entire file contents with:
```yaml
name: Pipeline A (uses shared template)

on:
  push:
    branches: [main, "scenario/**"]
  workflow_dispatch:

jobs:
  call-shared:
    uses: ./.github/workflows/shared-build.yml
```

**Step 2: Edit pipeline-b.yml**

Replace the entire file contents with:
```yaml
name: Pipeline B (uses shared template)

on:
  push:
    branches: [main, "scenario/**"]
  workflow_dispatch:

jobs:
  call-shared:
    uses: ./.github/workflows/shared-build.yml
```

**Step 3: Edit pipeline-c.yml**

Replace the entire file contents with:
```yaml
name: Pipeline C (uses shared template)

on:
  push:
    branches: [main, "scenario/**"]
  workflow_dispatch:

jobs:
  call-shared:
    uses: ./.github/workflows/shared-build.yml
```

**Step 4: Verify the scenario-3 patch still applies cleanly**

```bash
git apply --check scripts/scenario-3-config-drift.patch
```
Expected: no output (patch applies cleanly — it only touches `shared-build.yml`).

**Step 5: Commit**
```bash
git add .github/workflows/pipeline-a.yml .github/workflows/pipeline-b.yml .github/workflows/pipeline-c.yml
git commit -m "fix: remove hardcoded base_image from pipelines so shared template default takes effect"
```

---

## Task 2: Create Kubernetes app manifests

**Files:**
- Create: `k8s/namespace.yaml`
- Create: `k8s/deployment.yaml`
- Create: `k8s/service.yaml`

**Step 1: Create `k8s/namespace.yaml`**
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cicd-demo
```

**Step 2: Create `k8s/deployment.yaml`**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-app
  namespace: cicd-demo
  labels:
    app: checkout-app
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-app
  template:
    metadata:
      labels:
        app: checkout-app
    spec:
      containers:
        - name: checkout-app
          image: PLACEHOLDER
          ports:
            - containerPort: 5000
          readinessProbe:
            httpGet:
              path: /health
              port: 5000
            initialDelaySeconds: 5
            periodSeconds: 10
```

**Step 3: Create `k8s/service.yaml`**
```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-app
  namespace: cicd-demo
spec:
  type: LoadBalancer
  selector:
    app: checkout-app
  ports:
    - port: 80
      targetPort: 5000
```

**Step 4: Validate YAML syntax**
```bash
kubectl apply --dry-run=client -f k8s/
```
Expected: `namespace/cicd-demo configured (dry run)`, `deployment.apps/checkout-app configured (dry run)`, `service/checkout-app configured (dry run)`

**Step 5: Commit**
```bash
git add k8s/
git commit -m "feat: add k8s manifests for checkout-app (namespace, deployment, service)"
```

---

## Task 3: Create GitHub Actions exporter manifests

The exporter polls the GitHub API and exposes Prometheus metrics about CI run outcomes and durations. It runs in the `monitoring` namespace alongside kube-prometheus-stack.

**Files:**
- Create: `k8s/monitoring/github-actions-exporter.yaml`

**Step 1: Create `k8s/monitoring/github-actions-exporter.yaml`**
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: monitoring
---
apiVersion: v1
kind: Secret
metadata:
  name: github-exporter-token
  namespace: monitoring
type: Opaque
stringData:
  token: REPLACE_WITH_GITHUB_EXPORTER_TOKEN   # replace before applying
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: github-actions-exporter
  namespace: monitoring
  labels:
    app: github-actions-exporter
spec:
  replicas: 1
  selector:
    matchLabels:
      app: github-actions-exporter
  template:
    metadata:
      labels:
        app: github-actions-exporter
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "9999"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: exporter
          image: ghcr.io/cpanato/github-actions-exporter:latest
          ports:
            - containerPort: 9999
          env:
            - name: GITHUB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: github-exporter-token
                  key: token
            - name: GITHUB_REPOS
              value: "REPLACE_WITH_OWNER/cicd-demo-app"  # e.g. pratik/cicd-demo-app
            - name: GITHUB_REFRESH
              value: "60"
---
apiVersion: v1
kind: Service
metadata:
  name: github-actions-exporter
  namespace: monitoring
  labels:
    app: github-actions-exporter
spec:
  selector:
    app: github-actions-exporter
  ports:
    - port: 9999
      targetPort: 9999
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: github-actions-exporter
  namespace: monitoring
  labels:
    release: kube-prometheus-stack   # must match Helm release name
spec:
  selector:
    matchLabels:
      app: github-actions-exporter
  endpoints:
    - port: "9999"
      interval: 60s
      path: /metrics
```

**Step 2: Replace placeholders before committing**

Edit the file to replace:
- `REPLACE_WITH_GITHUB_EXPORTER_TOKEN` → leave as-is in git (it's a placeholder, actual token goes in at apply time — see Task 7)
- `REPLACE_WITH_OWNER/cicd-demo-app` → your actual GitHub username/cicd-demo-app

**Step 3: Validate YAML syntax**
```bash
kubectl apply --dry-run=client -f k8s/monitoring/github-actions-exporter.yaml
```
Expected: dry-run success for all 5 resources (namespace, secret, deployment, service, servicemonitor). The servicemonitor CRD only exists after kube-prometheus-stack is installed — skip this dry-run step until after Task 6.

**Step 4: Commit**
```bash
git add k8s/monitoring/
git commit -m "feat: add github-actions-exporter manifests for CI metrics in Prometheus"
```

---

## Task 4: Create Grafana dashboard ConfigMaps

Grafana auto-loads dashboards from ConfigMaps in the `monitoring` namespace labelled `grafana_dashboard: "1"`. Four dashboards cover the demo scenarios.

**Files:**
- Create: `k8s/monitoring/grafana-dashboards.yaml`

**Step 1: Create `k8s/monitoring/grafana-dashboards.yaml`**

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-dashboard-ci-overview
  namespace: monitoring
  labels:
    grafana_dashboard: "1"
data:
  ci-overview.json: |
    {
      "title": "CI Overview",
      "uid": "ci-overview",
      "panels": [
        {
          "type": "stat",
          "title": "Total Runs (last 24h)",
          "targets": [{"expr": "sum(increase(github_actions_run_conclusion_total[24h]))"}],
          "gridPos": {"h": 4, "w": 6, "x": 0, "y": 0}
        },
        {
          "type": "stat",
          "title": "Pass Rate %",
          "targets": [{"expr": "100 * sum(increase(github_actions_run_conclusion_total{conclusion=\"success\"}[24h])) / sum(increase(github_actions_run_conclusion_total[24h]))"}],
          "fieldConfig": {"defaults": {"unit": "percent", "thresholds": {"steps": [{"color": "red", "value": 0}, {"color": "yellow", "value": 70}, {"color": "green", "value": 90}]}}},
          "gridPos": {"h": 4, "w": 6, "x": 6, "y": 0}
        },
        {
          "type": "stat",
          "title": "Failure Rate %",
          "targets": [{"expr": "100 * sum(increase(github_actions_run_conclusion_total{conclusion=\"failure\"}[24h])) / sum(increase(github_actions_run_conclusion_total[24h]))"}],
          "fieldConfig": {"defaults": {"unit": "percent", "thresholds": {"steps": [{"color": "green", "value": 0}, {"color": "yellow", "value": 10}, {"color": "red", "value": 25}]}}},
          "gridPos": {"h": 4, "w": 6, "x": 12, "y": 0}
        },
        {
          "type": "timeseries",
          "title": "Run Outcomes Over Time",
          "targets": [
            {"expr": "sum by (conclusion) (increase(github_actions_run_conclusion_total[5m]))", "legendFormat": "{{conclusion}}"}
          ],
          "gridPos": {"h": 8, "w": 24, "x": 0, "y": 4}
        }
      ],
      "time": {"from": "now-24h", "to": "now"},
      "refresh": "30s",
      "schemaVersion": 36
    }
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-dashboard-branch-health
  namespace: monitoring
  labels:
    grafana_dashboard: "1"
data:
  branch-health.json: |
    {
      "title": "Branch Health",
      "uid": "branch-health",
      "panels": [
        {
          "type": "bargauge",
          "title": "Pass/Fail by Branch (last 30 runs)",
          "targets": [
            {"expr": "sum by (branch, conclusion) (increase(github_actions_run_conclusion_total[7d]))", "legendFormat": "{{branch}} - {{conclusion}}"}
          ],
          "gridPos": {"h": 12, "w": 24, "x": 0, "y": 0}
        }
      ],
      "time": {"from": "now-7d", "to": "now"},
      "refresh": "60s",
      "schemaVersion": 36
    }
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-dashboard-flake-tracker
  namespace: monitoring
  labels:
    grafana_dashboard: "1"
data:
  flake-tracker.json: |
    {
      "title": "Flake Tracker",
      "uid": "flake-tracker",
      "panels": [
        {
          "type": "stat",
          "title": "Failures in last 30 runs (scenario/2-flaky-test)",
          "targets": [{"expr": "sum(increase(github_actions_run_conclusion_total{conclusion=\"failure\", branch=\"scenario/2-flaky-test\"}[72h]))"}],
          "fieldConfig": {"defaults": {"thresholds": {"steps": [{"color": "green", "value": 0}, {"color": "yellow", "value": 3}, {"color": "red", "value": 8}]}}},
          "gridPos": {"h": 4, "w": 8, "x": 0, "y": 0}
        },
        {
          "type": "timeseries",
          "title": "Flaky branch run outcomes over time",
          "targets": [
            {"expr": "sum by (conclusion) (increase(github_actions_run_conclusion_total{branch=\"scenario/2-flaky-test\"}[5m]))", "legendFormat": "{{conclusion}}"}
          ],
          "gridPos": {"h": 8, "w": 24, "x": 0, "y": 4}
        }
      ],
      "time": {"from": "now-72h", "to": "now"},
      "refresh": "30s",
      "schemaVersion": 36
    }
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-dashboard-failure-timeline
  namespace: monitoring
  labels:
    grafana_dashboard: "1"
data:
  failure-timeline.json: |
    {
      "title": "Failure Timeline",
      "uid": "failure-timeline",
      "panels": [
        {
          "type": "timeseries",
          "title": "Failures by pipeline (last 2h) — Scenario 3 shows 3 simultaneous spikes",
          "targets": [
            {"expr": "sum by (workflow, conclusion) (increase(github_actions_run_conclusion_total{conclusion=\"failure\"}[2m]))", "legendFormat": "{{workflow}}"}
          ],
          "gridPos": {"h": 12, "w": 24, "x": 0, "y": 0}
        }
      ],
      "time": {"from": "now-2h", "to": "now"},
      "refresh": "30s",
      "schemaVersion": 36
    }
```

**Step 2: Commit**
```bash
git add k8s/monitoring/grafana-dashboards.yaml
git commit -m "feat: add Grafana dashboard ConfigMaps for CI observability (overview, branch health, flake tracker, failure timeline)"
```

---

## Task 5: Update ci.yml — real ECR push and EKS deploy

**Files:**
- Modify: `.github/workflows/ci.yml`

**Step 1: Replace the `build` job**

Find the current `build` job (lines 40–55) and replace with:
```yaml
  build:
    name: Build & Push Image
    runs-on: ubuntu-latest
    needs: test
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: actions/checkout@v4
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::${{ secrets.AWS_ACCOUNT_ID }}:role/github-actions-cicd-demo
          aws-region: ${{ secrets.AWS_REGION }}
      - name: Login to Amazon ECR
        id: login-ecr
        uses: aws-actions/amazon-ecr-login@v2
      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3
      - name: Build and push image
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ${{ secrets.AWS_ACCOUNT_ID }}.dkr.ecr.${{ secrets.AWS_REGION }}.amazonaws.com/cicd-demo-app:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

**Step 2: Replace the `deploy` job**

Find the current `deploy` job (lines 57–75) and replace with:
```yaml
  deploy:
    name: Deploy to EKS
    runs-on: ubuntu-latest
    needs: build
    if: github.ref == 'refs/heads/main'
    permissions:
      id-token: write
      contents: read
    env:
      DEPLOY_TOKEN: ${{ secrets.DEPLOY_TOKEN }}
    steps:
      - uses: actions/checkout@v4
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::${{ secrets.AWS_ACCOUNT_ID }}:role/github-actions-cicd-demo
          aws-region: ${{ secrets.AWS_REGION }}
      - name: Validate deploy token
        run: |
          if [ -z "$DEPLOY_TOKEN" ]; then
            echo "ERROR: DEPLOY_TOKEN not set — check repo secrets"
            exit 1
          fi
          echo "Deploy token present, proceeding with deploy"
      - name: Update kubeconfig
        run: aws eks update-kubeconfig --name ${{ secrets.EKS_CLUSTER_NAME }} --region ${{ secrets.AWS_REGION }}
      - name: Deploy to EKS
        run: |
          kubectl set image deployment/checkout-app \
            checkout-app=${{ secrets.AWS_ACCOUNT_ID }}.dkr.ecr.${{ secrets.AWS_REGION }}.amazonaws.com/cicd-demo-app:${{ github.sha }} \
            --namespace cicd-demo
          kubectl rollout status deployment/checkout-app --namespace cicd-demo --timeout=120s
```

**Step 3: Verify YAML is valid**
```bash
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))" && echo "YAML valid"
```
Expected: `YAML valid`

**Step 4: Commit**
```bash
git add .github/workflows/ci.yml
git commit -m "feat: replace dry-run build/deploy with real ECR push and kubectl deploy to EKS"
```

---

## Task 6: Provision EKS cluster and ECR repo (one-time infra setup)

These are terminal commands, not file changes. Run them once before anything else.

**Step 1: Install prerequisites if missing**
```bash
# Check all are present
eksctl version
aws --version
kubectl version --client
helm version
```
If any are missing: `brew install eksctl awscli kubernetes-cli helm`

**Step 2: Configure AWS CLI**
```bash
aws configure
# Enter: AWS Access Key ID, Secret Access Key, region (us-east-1), output format (json)
aws sts get-caller-identity   # verify auth works
```
Expected: JSON with your Account, UserId, Arn.

**Step 3: Create EKS cluster**
```bash
eksctl create cluster \
  --name cicd-demo-cluster \
  --region us-east-1 \
  --nodegroup-name workers \
  --node-type t3.medium \
  --nodes 2 \
  --managed
```
Expected: takes ~15 minutes. Ends with `EKS cluster "cicd-demo-cluster" in "us-east-1" region is ready`.

**Step 4: Verify cluster access**
```bash
kubectl get nodes
```
Expected: 2 nodes in `Ready` state.

**Step 5: Create ECR repository**
```bash
aws ecr create-repository --repository-name cicd-demo-app --region us-east-1
```
Expected: JSON with `repositoryUri` like `<ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/cicd-demo-app`. Note this URI — you'll need it in Task 7.

**Step 6: Create OIDC IAM role for GitHub Actions**

First, enable OIDC on the cluster:
```bash
eksctl utils associate-iam-oidc-provider \
  --cluster cicd-demo-cluster \
  --region us-east-1 \
  --approve
```

Create the IAM role trust policy. Save this as `/tmp/trust-policy.json` (replace `ACCOUNT_ID` and `GITHUB_ORG/REPO`):
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:GITHUB_ORG/cicd-demo-app:*"
        },
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        }
      }
    }
  ]
}
```

Create the role:
```bash
aws iam create-role \
  --role-name github-actions-cicd-demo \
  --assume-role-policy-document file:///tmp/trust-policy.json
```

Attach permissions:
```bash
# ECR full access
aws iam attach-role-policy \
  --role-name github-actions-cicd-demo \
  --policy-arn arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryFullAccess

# EKS describe (for kubeconfig)
aws iam attach-role-policy \
  --role-name github-actions-cicd-demo \
  --policy-arn arn:aws:iam::aws:policy/AmazonEKSClusterPolicy
```

Grant the role kubectl access in EKS:
```bash
eksctl create iamidentitymapping \
  --cluster cicd-demo-cluster \
  --region us-east-1 \
  --arn arn:aws:iam::ACCOUNT_ID:role/github-actions-cicd-demo \
  --group system:masters \
  --username github-actions
```

**Step 7: Install kube-prometheus-stack via Helm**
```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --set grafana.service.type=LoadBalancer \
  --set grafana.adminPassword=admin \
  --wait
```
Expected: `STATUS: deployed`. Takes ~3 minutes.

**Step 8: Get Grafana URL**
```bash
kubectl get svc kube-prometheus-stack-grafana -n monitoring
```
Expected: `EXTERNAL-IP` column shows a public hostname. May take 2 minutes to provision. Open in browser and log in with `admin` / `admin`.

---

## Task 7: Add GitHub secrets and deploy the exporter

**Step 1: Add secrets to the GitHub repo**
```bash
gh secret set AWS_ACCOUNT_ID --body "<your 12-digit AWS account ID>"
gh secret set AWS_REGION --body "us-east-1"
gh secret set EKS_CLUSTER_NAME --body "cicd-demo-cluster"
gh secret set DRDROID_API_TOKEN --body "<your DrDroid API token>"
gh secret set DEPLOY_TOKEN --body "fake-deploy-token-for-demo"
```

Create a fine-grained GitHub PAT with `Actions: read` scope on `cicd-demo-app`:
GitHub → Settings → Developer settings → Fine-grained tokens → Generate new token
```bash
gh secret set GITHUB_EXPORTER_TOKEN --body "<paste fine-grained PAT>"
```

**Step 2: Verify all secrets exist**
```bash
gh secret list
```
Expected: 6 secrets listed — `AWS_ACCOUNT_ID`, `AWS_REGION`, `EKS_CLUSTER_NAME`, `DRDROID_API_TOKEN`, `DEPLOY_TOKEN`, `GITHUB_EXPORTER_TOKEN`.

**Step 3: Apply the exporter manifest**

Edit `k8s/monitoring/github-actions-exporter.yaml` — replace the token placeholder in the Secret's `stringData.token` field with the actual PAT, and replace `REPLACE_WITH_OWNER` with your GitHub username:
```bash
# Edit the file manually before applying
kubectl apply -f k8s/monitoring/github-actions-exporter.yaml
```

**Step 4: Verify exporter is running**
```bash
kubectl get pods -n monitoring -l app=github-actions-exporter
```
Expected: pod in `Running` state (1/1 Ready).

**Step 5: Verify metrics are flowing**
```bash
kubectl port-forward svc/github-actions-exporter 9999:9999 -n monitoring &
curl -s http://localhost:9999/metrics | grep github_actions
```
Expected: lines starting with `github_actions_run_conclusion_total` and `github_actions_run_duration_seconds`.

Kill the port-forward after: `kill %1`

**Step 6: Apply Grafana dashboard ConfigMaps**
```bash
kubectl apply -f k8s/monitoring/grafana-dashboards.yaml
```

Wait 30 seconds, then open Grafana in the browser. Navigate to Dashboards — all four dashboards (`CI Overview`, `Branch Health`, `Flake Tracker`, `Failure Timeline`) should appear.

---

## Task 8: Initial app deploy to EKS

**Step 1: Apply app manifests**
```bash
kubectl apply -f k8s/
```
Expected: `namespace/cicd-demo created`, `deployment.apps/checkout-app created`, `service/checkout-app created`.

**Step 2: Push the initial image manually**
```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=us-east-1
ECR_URL="${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com/cicd-demo-app"

aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $ECR_URL
docker build -t cicd-demo-app .
docker tag cicd-demo-app:latest $ECR_URL:latest
docker push $ECR_URL:latest
```

**Step 3: Point the deployment at the initial image**
```bash
kubectl set image deployment/checkout-app \
  checkout-app=$ECR_URL:latest \
  --namespace cicd-demo
kubectl rollout status deployment/checkout-app --namespace cicd-demo
```
Expected: `deployment "checkout-app" successfully rolled out`

**Step 4: Verify the app is reachable**
```bash
kubectl get svc checkout-app -n cicd-demo
```
Note the `EXTERNAL-IP`. Then:
```bash
curl http://<EXTERNAL-IP>/health
```
Expected: `{"status": "ok"}`

---

## Task 9: Push repo to GitHub and verify green main

**Step 1: Initialize git if not already done**
```bash
cd "cicd-demo-app 2"
git status   # if "not a git repository", run: git init && git add . && git commit -m "initial: cicd demo app baseline"
```

**Step 2: Create GitHub repo and push**
```bash
gh repo create cicd-demo-app --public --source=. --remote=origin --push
```

**Step 3: Watch the first CI run**

Open the Actions tab. Wait for Lint → Test → Build & Push Image → Deploy to EKS → all green (~5–8 minutes). The `notify-drdroid` job should show as skipped (grey).

**Step 4: Verify the deploy landed**
```bash
kubectl get pods -n cicd-demo
```
Expected: 2 pods in `Running` state with the new image SHA in their name.

---

## Task 10: Set up DrDroid integrations

These steps are in the DrDroid UI at `aiops.drdroid.io`.

**Step 1: Get DrDroid API token**
Sign in → API Keys → Generate token → save it (already added as `DRDROID_API_TOKEN` in Task 7).

**Step 2: Install Slack app**
DrDroid dashboard → Integrations → Slack → Install. Invite `@DrDroid` to `#ci-alerts`.

**Step 3: Connect GitHub integration**
DrDroid → Integrations → GitHub → Connect. Grant read access to `cicd-demo-app`.

**Step 4: Connect Grafana integration**
DrDroid → Integrations → Grafana:
- URL: the Grafana LoadBalancer public URL from Task 6 Step 8
- Auth: generate a Grafana Service Account token (Grafana UI → Administration → Service Accounts → Add service account token)
- Test the connection — should show green

**Step 5: Index Assets**
DrDroid → Integrations → Index Assets. Wait for completion (~2–3 minutes).

**Step 6: Smoke test the full loop**
```bash
# Send a test alert directly
curl --fail-with-body -X POST \
  "https://playbooks.drdroid.io/alert-middleware/webhooks/alert/ingest" \
  -H "Authorization: Bearer <DRDROID_API_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "alert_title": "test alert — token check",
    "alert_message": "smoke test before recording",
    "severity": "info",
    "timestamp": "'$(date -u +"%Y-%m-%dT%H:%M:%SZ")'",
    "source": "manual_test",
    "tags": {},
    "metadata": {}
  }'
```
Expected: alert appears in DrDroid Alerts page AND in Slack `#ci-alerts`. Dismiss it.

---

## Task 11: Seed flaky run history for Scenario 2

**Step 1: Apply and push scenario 2 branch**
```bash
./scripts/apply-scenario.sh 2 --push
```

**Step 2: Seed 30 runs**
```bash
./scripts/seed-flaky-history.sh 30
```
This takes ~90 seconds to trigger all 30 runs. Wait ~10 minutes for all runs to finish.

**Step 3: Verify failure count**
```bash
gh run list --workflow=ci.yml --branch=scenario/2-flaky-test --limit=30
```
Expected: 5–10 failures in the list. If fewer than 5, run `./scripts/seed-flaky-history.sh 10` again.

**Step 4: Verify Grafana Flake Tracker shows the data**
Open the `Flake Tracker` dashboard. The "Failures in last 30 runs" stat panel should show 5–10. If it shows 0, wait 2 minutes for Prometheus to scrape the exporter, then refresh.

---

## Task 12: Dry-run all four scenarios

Run each scenario once to confirm the full loop works. Do NOT record yet — this is the rehearsal.

**Scenario 1 — Code regression**
```bash
./scripts/apply-scenario.sh 1 --push
```
Wait ~90s. Check: GitHub Actions red X → DrDroid alert lands → Run Investigation → verdict says "real regression in `calculate_total`, NOT a flake".

Reset:
```bash
git push origin --delete scenario/1-code-regression
git checkout main && git branch -D scenario/1-code-regression
```
Dismiss the alert in DrDroid.

**Scenario 2 — Flaky test**
```bash
gh workflow run ci.yml --ref scenario/2-flaky-test
```
If it passes, trigger again. When it fails: DrDroid alert → Run Investigation → verdict says "flake, ~6 of 30 runs, Grafana confirms, re-run recommended".

**Scenario 3 — Config drift**
```bash
./scripts/apply-scenario.sh 3 --push
```
Wait ~90s. Confirm three pipelines (Pipeline A, B, C) all go red. Three alerts in DrDroid. Run Investigation on any one → verdict cites `shared-build.yml` as common factor, references Failure Timeline in Grafana.

Reset:
```bash
git push origin --delete scenario/3-config-drift
git checkout main && git branch -D scenario/3-config-drift
```

**Scenario 4 — Secret rotation**
1. GitHub repo → Settings → Secrets → rename `DEPLOY_TOKEN` to `DEPLOY_TOKEN_V2`
2. `git commit --allow-empty -m "trigger deploy check" && git push`
3. Wait for lint/test/build to pass, deploy to fail.
4. DrDroid → Run Investigation → verdict: "DEPLOY_TOKEN missing, likely renamed/rotated"

Reset: rename secret back to `DEPLOY_TOKEN`, push an empty commit to confirm main is green.

---

## Task 13: Pre-recording checklist

Run top-to-bottom on recording day. Skip nothing.

**Environment:**
```bash
# Verify clean state
gh run list --workflow=ci.yml --branch=main --limit=1   # last run green
gh secret list                                           # all 6 secrets present
git branch --all | grep scenario                        # only scenario/2-flaky-test
kubectl get pods -n cicd-demo                           # checkout-app running
kubectl get pods -n monitoring -l app=github-actions-exporter  # exporter running
```

**Browser setup:**
- New browser profile, no extensions, no bookmarks bar
- Four tabs: GitHub Actions, Slack #ci-alerts (cleared), DrDroid Alerts (dismissed), Grafana CI Overview dashboard
- DrDroid Alerts page: empty (all old alerts dismissed)
- Slack #ci-alerts: messages cleared

**System:**
- Terminal: `clear && history -c`, font bumped, dark theme
- Phone on silent, laptop DND, all notifications off

---

## Task 14: Record

Follow `docs/RECORDING.md`. Segment order: intro pain → pitch → Scenario 1 → Scenario 3 → Scenario 2 → wrap.

Add one new shot for Grafana: after each DrDroid verdict, cut briefly to the relevant Grafana dashboard panel:
- Scenario 1: CI Overview failure rate spike
- Scenario 2: Flake Tracker "6 of 30" stat panel
- Scenario 3: Failure Timeline showing three simultaneous spikes

**Between scenarios:**
```bash
# After Scenario 1
git push origin --delete scenario/1-code-regression
git checkout main && git branch -D scenario/1-code-regression
# Dismiss alert in DrDroid

# After Scenario 3
git push origin --delete scenario/3-config-drift
git checkout main && git branch -D scenario/3-config-drift
# Dismiss alerts in DrDroid
```

**Editing additions over RECORDING.md:**
- Add Grafana cutaways (~5s each) after each DrDroid verdict panel
- Update segment 6 (wrap) to show the Grafana integrations page alongside GitHub + Slack in DrDroid
