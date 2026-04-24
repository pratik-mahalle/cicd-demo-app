# CI/CD Demo — EKS + Grafana + DrDroid Design

**Date:** 2026-04-23  
**Status:** Approved

---

## Goal

Enhance the cicd-demo-app with a real Kubernetes deployment (EKS), a full observability stack (kube-prometheus-stack + GitHub Actions exporter + Grafana dashboards), and DrDroid's Grafana integration — so the demo shows a production-realistic CI/CD pipeline where failures are surfaced in both Grafana and DrDroid simultaneously.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     GitHub Actions                       │
│  lint → test → build → push ECR → kubectl apply EKS     │
│                          │                               │
│                    notify-drdroid (on failure)           │
└──────────┬───────────────┴──────────────────────────────┘
           │                        │
           ▼                        ▼
     ┌──────────┐            ┌─────────────┐
     │   ECR    │            │   DrDroid   │
     │ (images) │            │  (alerts +  │
     └──────────┘            │investigation│
           │                 └──────┬──────┘
           ▼                        │ queries Grafana API
┌──────────────────────────────────────────────────────┐
│                     EKS Cluster                       │
│                                                       │
│  ┌─────────────────┐    ┌────────────────────────┐   │
│  │  cicd-demo ns   │    │    monitoring ns        │   │
│  │                 │    │                         │   │
│  │ checkout-app    │    │  kube-prometheus-stack  │   │
│  │ (Flask service) │    │  Prometheus             │   │
│  └─────────────────┘    │  Grafana (LoadBalancer) │   │
│                         │  GitHub Actions Exporter│   │
│                         │  (polls GitHub API)     │   │
│                         └─────────────────────────┘   │
└──────────────────────────────────────────────────────┘
```

---

## Infrastructure

**EKS Cluster**
- Region: `us-east-1` (or preferred region)
- 2 nodes, `t3.medium`
- Namespaces: `cicd-demo` (app), `monitoring` (observability stack)
- CI authenticates via OIDC — no long-lived AWS keys in GitHub secrets

**ECR**
- Repository: `cicd-demo-app`
- Images tagged with `github.sha`

**New GitHub secrets:**
```
AWS_ACCOUNT_ID
AWS_REGION
EKS_CLUSTER_NAME
GITHUB_EXPORTER_TOKEN   # fine-grained PAT, Actions:read scope
```

**Cluster provisioning (one-time):**
```bash
eksctl create cluster --name cicd-demo-cluster --region us-east-1 \
  --nodegroup-name workers --node-type t3.medium --nodes 2
```

**OIDC IAM role** must trust `token.actions.githubusercontent.com` for the repo and have permissions: `ecr:*`, `eks:DescribeCluster`, `sts:AssumeRoleWithWebIdentity`.

---

## Observability Stack

**kube-prometheus-stack** (Helm, `monitoring` namespace):
```bash
helm install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  --set grafana.service.type=LoadBalancer
```

**GitHub Actions Exporter** (`github-actions-exporter` by cpanato):
- Deployed as a pod in `monitoring` namespace
- Configured with `GITHUB_EXPORTER_TOKEN` and `GITHUB_REPO`
- Polls GitHub API every 60s
- Key metrics exposed:
  - `github_actions_run_conclusion_total` — success/failure/cancelled counts
  - `github_actions_run_duration_seconds` — job duration per workflow/branch
  - `github_actions_workflow_run_status` — current run status

**Grafana Dashboards** (provisioned via ConfigMap):

| Dashboard | Key Panels |
|-----------|-----------|
| CI Overview | Total runs, pass rate %, failure rate %, avg duration |
| Branch Health | Per-branch pass/fail breakdown (main vs scenario/*) |
| Flake Tracker | Test failure rate over last 30 runs (Scenario 2 evidence) |
| Failure Timeline | Failure timestamps — 3 simultaneous spikes (Scenario 3 evidence) |

Grafana exposed via LoadBalancer — public URL, no port-forwarding during recording.

---

## CI/CD Changes

**`ci.yml` build job** — replaces the current `push: false` with a real ECR push:
```yaml
- name: Configure AWS credentials (OIDC)
  uses: aws-actions/configure-aws-credentials@v4
  with:
    role-to-assume: arn:aws:iam::${{ secrets.AWS_ACCOUNT_ID }}:role/github-actions-cicd-demo
    aws-region: ${{ secrets.AWS_REGION }}
- name: Login to ECR
  uses: aws-actions/amazon-ecr-login@v2
- name: Build and push image
  uses: docker/build-push-action@v6
  with:
    push: true
    tags: ${{ secrets.AWS_ACCOUNT_ID }}.dkr.ecr.${{ secrets.AWS_REGION }}.amazonaws.com/cicd-demo-app:${{ github.sha }}
```

**`ci.yml` deploy job** — replaces dry-run with real kubectl:
```yaml
- name: Configure AWS credentials (OIDC)
  uses: aws-actions/configure-aws-credentials@v4
- name: Update kubeconfig
  run: aws eks update-kubeconfig --name ${{ secrets.EKS_CLUSTER_NAME }} --region ${{ secrets.AWS_REGION }}
- name: Deploy to EKS
  run: |
    kubectl set image deployment/checkout-app \
      checkout-app=${{ secrets.AWS_ACCOUNT_ID }}.dkr.ecr.${{ secrets.AWS_REGION }}.amazonaws.com/cicd-demo-app:${{ github.sha }} \
      -n cicd-demo
```

**`notify-drdroid` job** — unchanged.

**Scenario impact:**
- Scenarios 1, 2, 3 — fail before deploy stage; ECR never gets a push. Grafana shows failure spike.
- Scenario 4 — image pushed to ECR successfully, deploy stage fails (missing secret). More realistic failure point than before.

---

## Kubernetes Manifests

New `k8s/` directory:

**`k8s/namespace.yaml`**
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cicd-demo
```

**`k8s/deployment.yaml`**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-app
  namespace: cicd-demo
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
```

**`k8s/service.yaml`**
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

**Initial one-time deploy (before recording):**
```bash
kubectl apply -f k8s/
kubectl set image deployment/checkout-app \
  checkout-app=<ECR_URL>/cicd-demo-app:latest -n cicd-demo
```

---

## DrDroid + Grafana Integration

**Setup in DrDroid UI:**
- Integrations → Grafana
- URL: Grafana LoadBalancer public URL
- Auth: Grafana Service Account API key

**What changes in the investigation verdicts:**

Scenario 2 (flaky test):
> "6 of the last 30 runs failed — confirmed by Grafana Flake Tracker. No correlation with recent diffs. Verdict: flake."

Scenario 3 (config drift):
> "Three pipelines failed within a 2-minute window — visible in Grafana Failure Timeline. Common factor: shared-build.yml template. Verdict: config change, not code."

**Seeding requirement:** GitHub Actions exporter must have 30+ runs of history in Prometheus before recording — same timing as `seed-flaky-history.sh`. Run the seeding at least 10 minutes before recording so Prometheus has scraped the data.

---

## What Does NOT Change

- `app/checkout.py` and `tests/test_checkout.py` — unchanged
- All four scenario patches — unchanged
- `scripts/apply-scenario.sh` — unchanged
- `scripts/seed-flaky-history.sh` — unchanged
- `notify-drdroid` job in `ci.yml` — unchanged
- `docs/RECORDING.md` and `docs/VOICE-OVER.md` — will need minor updates to reference Grafana in the recording segments
