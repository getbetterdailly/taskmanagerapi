# ArgoCD GitOps Deployment Guide

Deploy Task Manager API using GitOps principles with ArgoCD.

## What is GitOps?

Git is the single source of truth for your deployments:
- Code in Git → Deployed to Kubernetes
- Git commit → Auto deployment
- Git rollback → Auto rollback

**ArgoCD** watches your Git repo and keeps K8s in sync.

---

## Architecture

```
GitHub Repo → ArgoCD → Kubernetes Cluster
    ↓           ↓              ↓
  Helm      Monitors       Deploys
  Charts    Changes        Resources
```

---

## Prerequisites

```bash
# Kubernetes cluster running
kubectl cluster-info

# kubectl access
kubectl get nodes
```

---

## Install ArgoCD

### Quick Install

```bash
# Create namespace
kubectl create namespace argocd

# Install ArgoCD
kubectl apply -n argocd -f \
  https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# Wait for pods
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=argocd-server -n argocd --timeout=300s
```

### Access UI

```bash
# Port forward
kubectl port-forward svc/argocd-server -n argocd 8080:443

# Get admin password
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d

# Login at https://localhost:8080
# Username: admin
# Password: (from above)
```

### Install CLI

```bash
# macOS
brew install argocd

# Linux
curl -sSL -o /usr/local/bin/argocd https://github.com/argoproj/argo-cd/releases/latest/download/argocd-linux-amd64
chmod +x /usr/local/bin/argocd

# Login via CLI
argocd login localhost:8080
```

---

## Deploy Application

### Method 1: Using kubectl

```bash
# Apply application manifest
kubectl apply -f argocd/application.yaml

# Check status
kubectl get applications -n argocd

# Watch sync
argocd app get task-manager --watch
```

### Method 2: Using ArgoCD CLI

```bash
# Create app
argocd app create task-manager \
  --repo https://github.com/your-org/task-manager-api.git \
  --path helm/task-manager \
  --dest-server https://kubernetes.default.svc \
  --dest-namespace task-manager \
  --sync-policy automated

# Sync app
argocd app sync task-manager

# Get status
argocd app get task-manager
```

### Method 3: Using UI

1. Login to ArgoCD UI
2. Click "New App"
3. Fill in:
   - App Name: `task-manager`
   - Project: `default`
   - Sync Policy: `Automatic`
   - Repository URL: `https://github.com/your-org/task-manager-api.git`
   - Path: `helm/task-manager`
   - Cluster: `https://kubernetes.default.svc`
   - Namespace: `task-manager`
4. Click "Create"

---

## GitOps Workflow

### 1. Make Code Change

```bash
# Update image tag in values.yaml
echo "image:
  tag: v1.0.1" >> helm/task-manager/values.yaml

git add .
git commit -m "Update to v1.0.1"
git push
```

### 2. ArgoCD Detects Change

ArgoCD polls Git every 3 minutes (configurable).

### 3. Auto Sync

With automated sync enabled:
```yaml
syncPolicy:
  automated:
    prune: true      # Delete resources not in Git
    selfHeal: true   # Fix manual changes
```

ArgoCD automatically applies changes!

### 4. Monitor

```bash
# Watch sync
argocd app get task-manager --watch

# View history
argocd app history task-manager
```

---

## Multi-Environment Setup

### Deploy All Environments

```bash
# Apply all environments
kubectl apply -f argocd/application-envs.yaml

# Check apps
argocd app list
```

You'll see:
- `task-manager-dev` (develop branch)
- `task-manager-staging` (main branch)
- `task-manager-prod` (manual sync)

### Environment-Specific Workflow

**Development:**
```bash
git checkout develop
# make changes
git push
# ArgoCD auto-deploys to dev
```

**Staging:**
```bash
git checkout main
git merge develop
git push
# ArgoCD auto-deploys to staging
```

**Production:**
```bash
git tag v1.0.1
git push --tags
# Manual approval in ArgoCD UI
argocd app sync task-manager-prod
```

---

## Application Configuration

### Automatic Sync

```yaml
syncPolicy:
  automated:
    prune: true
    selfHeal: true
```

**prune**: Delete resources removed from Git
**selfHeal**: Revert manual kubectl changes

### Manual Sync

```yaml
syncPolicy:
  automated: null  # Disable auto-sync
```

Sync manually:
```bash
argocd app sync task-manager-prod
```

### Sync Options

```yaml
syncPolicy:
  syncOptions:
    - CreateNamespace=true    # Auto-create namespace
    - PruneLast=true          # Delete resources last
    - RespectIgnoreDifferences=true
```

---

## Rollback

### Via CLI

```bash
# List history
argocd app history task-manager

# Rollback to previous
argocd app rollback task-manager

# Rollback to specific revision
argocd app rollback task-manager 5
```

### Via UI

1. Go to application
2. Click "History and Rollback"
3. Select revision
4. Click "Rollback"

### Via Git

```bash
# Revert commit
git revert HEAD
git push

# ArgoCD will auto-deploy the revert!
```

---

## Health Status

ArgoCD shows health status for each resource:

- **Healthy** ✅ - Resource is working
- **Progressing** 🔄 - Deployment in progress
- **Degraded** ⚠️ - Resource has issues
- **Missing** ❌ - Resource not found

```bash
# Check health
argocd app get task-manager

# View details
kubectl get applications task-manager -n argocd -o yaml
```

---

## Sync Strategies

### Auto-Sync

Resources immediately sync on Git change.

```yaml
syncPolicy:
  automated:
    prune: true
    selfHeal: true
```

### Manual Sync

Requires approval before deployment.

```yaml
syncPolicy:
  automated: null
```

### Sync Windows

Only sync during specific times:

```yaml
syncPolicy:
  syncOptions:
    - Validate=false
  automated:
    prune: true
  syncWindow:
    - kind: allow
      schedule: '0 9 * * *'  # 9 AM daily
      duration: 1h
      applications:
        - task-manager-prod
```

---

## Hooks

Execute actions during sync:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: db-migration
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: HookSucceeded
spec:
  template:
    spec:
      containers:
      - name: migration
        image: task-manager-api:latest
        command: ["./run-migrations.sh"]
```

Hook types:
- `PreSync` - Before sync
- `Sync` - During sync
- `PostSync` - After sync
- `SyncFail` - On failure

---

## Notifications

### Slack Integration

```bash
# Add Slack integration
kubectl apply -n argocd -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-notifications-cm
data:
  service.slack: |
    token: xoxb-your-token
  template.app-deployed: |
    message: |
      Application {{.app.metadata.name}} deployed!
  trigger.on-deployed: |
    - when: app.status.operationState.phase in ['Succeeded']
      send: [app-deployed]
EOF
```

### Email Notifications

```yaml
service.email: |
  username: your-email@gmail.com
  password: your-app-password
  host: smtp.gmail.com
  port: 587
```

---

## Troubleshooting

### App Out of Sync

```bash
# Force sync
argocd app sync task-manager --force

# Refresh app
argocd app refresh task-manager
```

### Sync Fails

```bash
# View logs
argocd app logs task-manager

# Get details
argocd app get task-manager
kubectl describe application task-manager -n argocd
```

### Resources Not Deploying

```bash
# Check diff
argocd app diff task-manager

# Validate manifests
kubectl apply --dry-run=client -f helm/task-manager/
```

---

## Best Practices

### 1. Separate Repos

**Option A:** One repo for everything
```
task-manager-api/
├── src/
├── helm/
└── argocd/
```

**Option B:** Separate config repo (recommended)
```
task-manager-api/       # Application code
task-manager-config/    # Kubernetes manifests
```

### 2. Environment Branches

- `develop` → dev
- `main` → staging
- `v*` tags → production

### 3. Use App of Apps

Deploy multiple apps with one application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: app-of-apps
spec:
  source:
    path: argocd/apps
  syncPolicy:
    automated: {}
```

### 4. Secret Management

Don't store secrets in Git!

Use:
- Sealed Secrets
- External Secrets Operator
- Vault

---

## Monitoring

### Prometheus Metrics

ArgoCD exposes Prometheus metrics:

```bash
kubectl port-forward svc/argocd-metrics -n argocd 8082:8082
curl http://localhost:8082/metrics
```

### Grafana Dashboard

Import ArgoCD dashboard (ID: 14584) in Grafana.

---

## CI/CD Integration

### With Jenkins

```groovy
stage('Update Manifest') {
    steps {
        sh """
            cd helm/task-manager
            sed -i 's/tag:.*/tag: ${BUILD_NUMBER}/' values.yaml
            git add values.yaml
            git commit -m "Update image to ${BUILD_NUMBER}"
            git push
        """
    }
}
```

### With GitHub Actions

```yaml
- name: Update Image Tag
  run: |
    cd helm/task-manager
    yq eval '.image.tag = "${{ github.run_number }}"' -i values.yaml
    git add values.yaml
    git commit -m "Update to build ${{ github.run_number }}"
    git push
```

---

## Comparison: Traditional vs GitOps

**Traditional:**
```bash
kubectl apply -f manifest.yaml
# Hope it worked
# No history
# Manual rollback
```

**GitOps:**
```bash
git push
# ArgoCD deploys automatically
# Full Git history
# Git revert = automatic rollback
```

---

## Quick Commands Reference

```bash
# List apps
argocd app list

# Get app details
argocd app get APP_NAME

# Sync app
argocd app sync APP_NAME

# Delete app
argocd app delete APP_NAME

# Rollback
argocd app rollback APP_NAME

# View history
argocd app history APP_NAME

# View logs
argocd app logs APP_NAME
```

---

## Next Steps

- Set up notifications (Slack/Email)
- Configure RBAC
- Add multiple clusters
- Implement progressive delivery (Argo Rollouts)

---

**Remember:** With GitOps, Git is the source of truth!
- Want to deploy? → Git push
- Want to rollback? → Git revert
- Want to see history? → Git log
