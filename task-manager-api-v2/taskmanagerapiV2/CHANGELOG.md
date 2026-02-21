# Changelog

All notable changes to this project will be documented in this file.

## [2.0.0] - 2024-02-22

### Added
- ✨ **Helm Charts** for Kubernetes deployment
  - Complete Helm chart with customizable values
  - Support for multiple environments
  - Templated deployments for flexibility
  
- 🔄 **Jenkins CI/CD Pipeline**
  - Complete Jenkinsfile for automated builds
  - Multi-stage pipeline (Build → Test → Deploy)
  - Support for dev, staging, and production deployments
  
- ☁️ **Terraform Infrastructure**
  - AWS infrastructure as code
  - VPC, EC2, RDS, ElastiCache resources
  - Auto-scaling and load balancing
  
- 🔁 **ArgoCD GitOps**
  - GitOps deployment manifests
  - Multi-environment setup
  - Automated sync from Git

### Documentation
- Added HELM_GUIDE.md
- Added JENKINS_GUIDE.md
- Added TERRAFORM_GUIDE.md
- Added ARGOCD_GUIDE.md
- Added GIT_GUIDE.md
- Added PUSH_CHECKLIST.md

### Changed
- Updated README.md with v2 features
- Improved project structure documentation

## [1.0.0] - 2024-02-20

### Added
- Initial release
- Spring Boot application with REST API
- Docker and Docker Compose support
- Kubernetes manifests
- Complete documentation
- Training guides

### Features
- Task CRUD operations
- PostgreSQL database integration
- Redis caching
- Health checks and monitoring
- Externalized configuration
