# Task Manager API v2.0 - Complete DevOps Training Project

A production-ready Spring Boot REST API showcasing the complete DevOps lifecycle: from development to automated deployment across multiple environments.

## 🎉 Version 2.0 - Full DevOps Stack!

**New in v2:**
- ✨ **Helm Charts** - Kubernetes package management
- 🔄 **Jenkins CI/CD** - Automated build and deployment pipeline
- ☁️ **Terraform** - AWS infrastructure as code
- 🔁 **ArgoCD** - GitOps continuous deployment
- 📚 **Comprehensive Guides** - Step-by-step documentation for everything

---

## 📋 What You Get

### Application
- Spring Boot 2.7.18 REST API
- PostgreSQL database (RDS for AWS)
- Redis caching (ElastiCache for AWS)
- Health checks & Prometheus metrics
- Externalized configuration

### Deployment Options
1. **Local** - H2 database, optional Redis
2. **Docker** - Single container deployment
3. **Docker Compose** - Multi-container stack
4. **Kubernetes** - Raw manifests
5. **Helm** - Parameterized K8s deployment
6. **Terraform** - Full AWS infrastructure
7. **ArgoCD** - GitOps deployment

### CI/CD
- Complete Jenkins pipeline
- Multi-stage builds (Build → Test → Deploy)
- Docker image building and pushing
- Automated K8s deployments

---

## 🚀 Quick Start

### Local Development

```bash
# Run locally
./start.sh

# Or manually
mvn spring-boot:run

# Access at
curl http://localhost:8080/actuator/health
```

### Docker

```bash
# Build and run
docker build -t task-manager-api .
docker run -p 8080:8080 task-manager-api
```

### Docker Compose

```bash
# Full stack (app + PostgreSQL + Redis)
docker-compose up -d
```

### Kubernetes

```bash
# Using kubectl
./deploy.sh k8s

# Or using Helm
helm install task-manager ./helm/task-manager
```

### Terraform (AWS)

```bash
cd terraform/aws
terraform init
terraform apply
```

### ArgoCD (GitOps)

```bash
kubectl apply -f argocd/application.yaml
```

---

## 📚 Complete Documentation

| Guide | Description |
|-------|-------------|
| **[README.md](README.md)** | This file - overview |
| **[TRAINING_GUIDE.md](TRAINING_GUIDE.md)** | Learning exercises |
| **[QUICK_REFERENCE.md](QUICK_REFERENCE.md)** | Command cheat sheet |
| **[DOCKER_K8S_GUIDE.md](DOCKER_K8S_GUIDE.md)** | Docker & Kubernetes deployment |
| **[K8S_QUICK_REFERENCE.md](K8S_QUICK_REFERENCE.md)** | kubectl commands |
| **[DOCKER_K8S_EXERCISES.md](DOCKER_K8S_EXERCISES.md)** | Hands-on exercises |
| **[HELM_GUIDE.md](HELM_GUIDE.md)** | Helm deployment guide |
| **[JENKINS_GUIDE.md](JENKINS_GUIDE.md)** | CI/CD pipeline setup |
| **[TERRAFORM_GUIDE.md](TERRAFORM_GUIDE.md)** | AWS infrastructure guide |
| **[ARGOCD_GUIDE.md](ARGOCD_GUIDE.md)** | GitOps deployment |
| **[GIT_GUIDE.md](GIT_GUIDE.md)** | What to commit |
| **[PUSH_CHECKLIST.md](PUSH_CHECKLIST.md)** | Pre-commit checklist |
| **[CHANGELOG.md](CHANGELOG.md)** | Version history |

---

## 🛣️ DevOps Journey

This project demonstrates the complete DevOps lifecycle:

```
1. Local Dev (H2 + local Redis)
   ↓
2. Docker (Containerize)
   ↓
3. Docker Compose (Multi-container)
   ↓
4. Kubernetes (Orchestration)
   ↓
5. Helm (Package Management)
   ↓
6. Jenkins (CI/CD Automation)
   ↓
7. Terraform (Infrastructure as Code)
   ↓
8. ArgoCD (GitOps Deployment)
```

---

## 📁 Project Structure

```
task-manager-api/
├── src/                          # Application source code
│   └── main/
│       ├── java/                 # Java classes
│       └── resources/            # Config files
│           ├── application.yml         # Main config
│           ├── application-local.yml   # Local profile
│           ├── application-docker.yml  # Docker profile
│           └── application-k8s.yml     # K8s profile
│
├── k8s/                          # Kubernetes manifests
│   ├── namespace.yaml
│   ├── configmap.yaml
│   ├── secret.yaml
│   ├── app-deployment.yaml
│   ├── postgres-deployment.yaml
│   ├── redis-deployment.yaml
│   └── ...
│
├── helm/                         # Helm charts
│   └── task-manager/
│       ├── Chart.yaml
│       ├── values.yaml
│       └── templates/
│
├── terraform/                    # Terraform IaC
│   └── aws/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
│
├── argocd/                       # ArgoCD manifests
│   ├── application.yaml
│   └── application-envs.yaml
│
├── Dockerfile                    # Docker build
├── docker-compose.yml            # Multi-container
├── Jenkinsfile                   # CI/CD pipeline
├── pom.xml                       # Maven config
└── *.md                          # Documentation
```

---

## 🎯 API Endpoints

Base URL: `http://localhost:8080/api/v1`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/tasks` | List all tasks |
| GET | `/tasks/{id}` | Get specific task |
| GET | `/tasks/status/{status}` | Filter by status |
| POST | `/tasks` | Create new task |
| PUT | `/tasks/{id}` | Update task |
| DELETE | `/tasks/{id}` | Delete task |
| GET | `/health` | Health check |

### Example: Create a Task

```bash
curl -X POST http://localhost:8080/api/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Deploy to production",
    "description": "Use ArgoCD for GitOps deployment",
    "status": "TODO",
    "priority": "HIGH"
  }'
```

---

## ⚙️ Configuration

All configuration is externalized via environment variables:

```bash
# Database
export DB_URL=jdbc:postgresql://localhost:5432/taskdb
export DB_USERNAME=taskuser
export DB_PASSWORD=secret

# Redis
export REDIS_HOST=localhost
export REDIS_PORT=6379

# Application
export SERVER_PORT=8080
export SPRING_PROFILE=local
```

See `.env.example` for all available variables.

---

## 🧪 Testing

```bash
# Unit tests
mvn test

# Integration tests
mvn verify

# Build without tests
mvn package -DskipTests
```

---

## 🔍 Monitoring

### Health Checks

```bash
# Spring Actuator
curl http://localhost:8080/actuator/health

# Detailed health (includes DB, Redis)
curl http://localhost:8080/actuator/health | jq

# Prometheus metrics
curl http://localhost:8080/actuator/prometheus
```

### Database Console (Local)

Access H2 console: `http://localhost:8080/api/h2-console`
- URL: `jdbc:h2:mem:taskdb`
- User: `sa`
- Password: (empty)

---

## 📦 Deployment Guides

### Helm (Recommended for K8s)

```bash
# Install
helm install task-manager ./helm/task-manager

# Upgrade
helm upgrade task-manager ./helm/task-manager \
  --set image.tag=v2.0.0

# Rollback
helm rollback task-manager
```

See [HELM_GUIDE.md](HELM_GUIDE.md) for details.

### Jenkins Pipeline

```groovy
// Jenkinsfile handles:
// - Build
// - Test
// - Docker image creation
// - Deployment to K8s
```

See [JENKINS_GUIDE.md](JENKINS_GUIDE.md) for setup.

### Terraform

```bash
cd terraform/aws
terraform init
terraform plan
terraform apply
```

See [TERRAFORM_GUIDE.md](TERRAFORM_GUIDE.md) for AWS deployment.

### ArgoCD

```bash
kubectl apply -f argocd/application.yaml
```

See [ARGOCD_GUIDE.md](ARGOCD_GUIDE.md) for GitOps setup.

---

## 🎓 Learning Path

**Week 1-2:** Local development + Docker
**Week 3:** Kubernetes basics
**Week 4:** Helm charts
**Week 5:** Jenkins CI/CD
**Week 6:** Terraform infrastructure
**Week 7:** ArgoCD GitOps
**Week 8:** Production best practices

---

## 🔐 Security Notes

- `.gitignore` configured to exclude secrets
- Demo passwords in repo (change for production!)
- Use proper secret management (Vault, AWS Secrets Manager)
- Review [GIT_GUIDE.md](GIT_GUIDE.md) before committing

---

## 🐛 Troubleshooting

### Application won't start

```bash
# Check logs
docker logs task-manager-api
kubectl logs -f -l app=task-manager-api

# Verify config
echo $DB_URL
echo $REDIS_HOST
```

### Database connection fails

```bash
# Test connection
psql -h localhost -U taskuser -d taskdb

# Check K8s service
kubectl get svc postgres-service
```

### Redis connection fails

```bash
# Test Redis
redis-cli ping

# Check K8s service
kubectl get svc redis-service
```

---

## 💡 Best Practices Demonstrated

✅ Externalized configuration
✅ Health checks and readiness probes
✅ Distributed caching
✅ Containerization
✅ Infrastructure as Code
✅ GitOps deployment
✅ CI/CD automation
✅ Multi-environment support
✅ Monitoring and observability
✅ Security best practices

---

## 🤝 Contributing

This is a training project. Fork it, experiment, learn!

```bash
git checkout -b feature/my-improvement
git commit -m "Add awesome feature"
git push origin feature/my-improvement
```

---

## 📄 License

This project is for educational purposes.

---

## 🙏 Acknowledgments

Built for DevOps training to demonstrate:
- Modern application development
- Cloud-native patterns
- DevOps best practices
- Complete automation workflows

---

## 🔗 Resources

- [Spring Boot Docs](https://spring.io/projects/spring-boot)
- [Docker Docs](https://docs.docker.com/)
- [Kubernetes Docs](https://kubernetes.io/docs/)
- [Helm Docs](https://helm.sh/docs/)
- [Terraform Docs](https://www.terraform.io/docs/)
- [ArgoCD Docs](https://argo-cd.readthedocs.io/)

---

## 📞 Support

Check the documentation in this repo:
- Having issues? See troubleshooting sections
- Want to learn? Follow the training guides
- Need examples? Check the exercise files

---

**Happy Learning! 🚀**

*From local development to production deployment - this project covers it all!*
