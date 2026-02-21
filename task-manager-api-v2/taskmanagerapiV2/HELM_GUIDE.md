# Helm Deployment Guide

Complete guide for deploying Task Manager API using Helm charts.

## What is Helm?

Helm is the package manager for Kubernetes. It simplifies deployment by:
- Templating Kubernetes manifests
- Managing releases and rollbacks
- Parameterizing configurations
- Versioning deployments

Think of it as apt/yum for Kubernetes.

---

## Prerequisites

```bash
# Install Helm
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# Verify installation
helm version

# Add Helm repos (optional)
helm repo add stable https://charts.helm.sh/stable
helm repo update
```

---

## Quick Start

```bash
# 1. Build Docker image
docker build -t task-manager-api:latest .

# 2. Load to Minikube (if using)
minikube image load task-manager-api:latest

# 3. Install with Helm
helm install task-manager ./helm/task-manager

# 4. Check deployment
helm list
kubectl get all -n task-manager
```

---

## Chart Structure

```
helm/task-manager/
├── Chart.yaml              # Chart metadata
├── values.yaml             # Default values
└── templates/
    ├── _helpers.tpl        # Template helpers
    ├── deployment.yaml     # App deployment
    ├── service.yaml        # Service
    ├── secret.yaml         # Secrets
    ├── hpa.yaml           # Autoscaler
    ├── postgres.yaml       # PostgreSQL
    └── redis.yaml          # Redis
```

---

## Basic Commands

### Install

```bash
# Install with default values
helm install task-manager ./helm/task-manager

# Install in specific namespace
helm install task-manager ./helm/task-manager -n task-manager --create-namespace

# Install with custom values
helm install task-manager ./helm/task-manager -f custom-values.yaml

# Dry run (see what will be deployed)
helm install task-manager ./helm/task-manager --dry-run --debug
```

### Upgrade

```bash
# Upgrade release
helm upgrade task-manager ./helm/task-manager

# Upgrade with new values
helm upgrade task-manager ./helm/task-manager --set image.tag=v2.0.0

# Upgrade with values file
helm upgrade task-manager ./helm/task-manager -f production-values.yaml
```

### Rollback

```bash
# List release history
helm history task-manager

# Rollback to previous version
helm rollback task-manager

# Rollback to specific revision
helm rollback task-manager 3
```

### Uninstall

```bash
# Uninstall release
helm uninstall task-manager

# Uninstall and keep history
helm uninstall task-manager --keep-history
```

---

## Customizing Values

### Method 1: Command Line

```bash
helm install task-manager ./helm/task-manager \
  --set image.tag=v1.0.1 \
  --set replicaCount=3 \
  --set resources.requests.memory=1Gi
```

### Method 2: Values File

Create `my-values.yaml`:

```yaml
replicaCount: 3

image:
  tag: v1.0.1

resources:
  requests:
    memory: 1Gi
    cpu: 500m

config:
  database:
    url: jdbc:postgresql://my-db:5432/taskdb
  
autoscaling:
  enabled: true
  maxReplicas: 15
```

Then install:

```bash
helm install task-manager ./helm/task-manager -f my-values.yaml
```

### Method 3: Multiple Files

```bash
# Combine multiple value files
helm install task-manager ./helm/task-manager \
  -f values.yaml \
  -f production-values.yaml \
  -f secrets.yaml
```

---

## Environment-Specific Deployments

### Development

`values-dev.yaml`:
```yaml
replicaCount: 1

resources:
  requests:
    memory: 256Mi
    cpu: 100m

config:
  logging:
    levelApp: DEBUG

autoscaling:
  enabled: false
```

Deploy:
```bash
helm install task-manager-dev ./helm/task-manager \
  -f values-dev.yaml \
  -n dev --create-namespace
```

### Production

`values-prod.yaml`:
```yaml
replicaCount: 5

resources:
  requests:
    memory: 1Gi
    cpu: 500m

config:
  logging:
    levelApp: INFO

autoscaling:
  enabled: true
  maxReplicas: 20

ingress:
  enabled: true
  hosts:
    - host: api.example.com
```

Deploy:
```bash
helm install task-manager-prod ./helm/task-manager \
  -f values-prod.yaml \
  -n production --create-namespace
```

---

## Useful Commands

### Inspect Chart

```bash
# Lint chart
helm lint ./helm/task-manager

# Show values
helm show values ./helm/task-manager

# Show chart details
helm show chart ./helm/task-manager

# Show all info
helm show all ./helm/task-manager
```

### Manage Releases

```bash
# List releases
helm list
helm list --all-namespaces

# Get release status
helm status task-manager

# Get release values
helm get values task-manager

# Get release manifest
helm get manifest task-manager

# Get release notes
helm get notes task-manager
```

### Template Rendering

```bash
# Render templates locally
helm template task-manager ./helm/task-manager

# Render with specific values
helm template task-manager ./helm/task-manager -f my-values.yaml

# Render and save to file
helm template task-manager ./helm/task-manager > rendered.yaml
```

---

## Managing Secrets

### Option 1: Helm Secrets Plugin

```bash
# Install helm-secrets
helm plugin install https://github.com/jkroepke/helm-secrets

# Create encrypted secrets file
cat > secrets.yaml <<EOF
secrets:
  dbPassword: mySecretPassword123
  redisPassword: redisSecret456
EOF

# Encrypt
helm secrets enc secrets.yaml

# Deploy with secrets
helm secrets install task-manager ./helm/task-manager -f secrets.yaml.dec
```

### Option 2: External Secrets

Use existing Kubernetes secrets:

```yaml
# In values.yaml
secrets:
  existingSecret: my-existing-secret
```

Create secret separately:
```bash
kubectl create secret generic my-existing-secret \
  --from-literal=db-password=mypass \
  --from-literal=redis-password=redispass
```

---

## Helm Hooks

Our chart doesn't use hooks yet, but you can add them:

```yaml
# pre-install hook
apiVersion: batch/v1
kind: Job
metadata:
  name: pre-install-job
  annotations:
    "helm.sh/hook": pre-install
    "helm.sh/hook-weight": "-5"
    "helm.sh/hook-delete-policy": hook-succeeded
spec:
  template:
    spec:
      containers:
      - name: db-setup
        image: postgres:15-alpine
        command: ["psql", "-c", "CREATE DATABASE IF NOT EXISTS taskdb"]
```

---

## Packaging and Distribution

### Create Package

```bash
# Package chart
helm package ./helm/task-manager

# This creates: task-manager-1.0.0.tgz
```

### Chart Museum (Private Repo)

```bash
# Install ChartMuseum
helm repo add chartmuseum https://chartmuseum.github.io/charts
helm install chartmuseum chartmuseum/chartmuseum

# Upload chart
curl --data-binary "@task-manager-1.0.0.tgz" http://localhost:8080/api/charts

# Add repo
helm repo add my-repo http://localhost:8080

# Install from repo
helm install task-manager my-repo/task-manager
```

---

## Troubleshooting

### Deployment Fails

```bash
# Check what's being deployed
helm template task-manager ./helm/task-manager

# Debug
helm install task-manager ./helm/task-manager --debug --dry-run

# Check events
kubectl get events -n task-manager --sort-by='.lastTimestamp'
```

### Values Not Applied

```bash
# Verify values
helm get values task-manager

# Check manifest
helm get manifest task-manager | grep -A 5 "kind: Deployment"
```

### Release Stuck

```bash
# Check status
helm status task-manager

# Force delete
helm uninstall task-manager --no-hooks

# Clean up resources
kubectl delete all -l app.kubernetes.io/instance=task-manager -n task-manager
```

---

## Best Practices

1. **Version Everything**
   - Tag Docker images
   - Version Helm charts
   - Use specific versions in production

2. **Use Values Files**
   - Don't hardcode values
   - Environment-specific files
   - Keep secrets separate

3. **Test Before Deploy**
   ```bash
   helm lint ./helm/task-manager
   helm template ./helm/task-manager | kubectl apply --dry-run=client -f -
   ```

4. **Document Changes**
   - Update CHANGELOG
   - Document breaking changes
   - Version bump appropriately

5. **Use Namespaces**
   ```bash
   helm install task-manager ./helm/task-manager -n production
   ```

---

## Comparison: Raw K8s vs Helm

### Raw Kubernetes

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secret.yaml
kubectl apply -f k8s/postgres-deployment.yaml
kubectl apply -f k8s/redis-deployment.yaml
kubectl apply -f k8s/app-deployment.yaml
kubectl apply -f k8s/app-service.yaml

# Different for each environment!
```

### Helm

```bash
# Same command, different values
helm install task-manager ./helm/task-manager -f dev-values.yaml
helm install task-manager ./helm/task-manager -f prod-values.yaml

# Easy rollbacks
helm rollback task-manager
```

---

## Next Steps

- **GitOps**: Deploy with ArgoCD
- **CI/CD**: Integrate with Jenkins
- **Monitoring**: Add Prometheus annotations
- **Security**: Use Sealed Secrets or Vault

---

## Quick Reference

```bash
# Install
helm install RELEASE CHART

# Upgrade
helm upgrade RELEASE CHART

# Rollback
helm rollback RELEASE [REVISION]

# Uninstall
helm uninstall RELEASE

# List
helm list

# Status
helm status RELEASE

# Values
helm get values RELEASE
```

---

**Pro Tip:** Always test in dev before production!

```bash
# Dev
helm install task-manager-dev ./helm/task-manager -f values-dev.yaml

# Test thoroughly

# Prod
helm install task-manager-prod ./helm/task-manager -f values-prod.yaml
```
