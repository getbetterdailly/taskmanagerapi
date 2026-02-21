# Jenkins CI/CD Pipeline Guide

Complete guide for setting up Jenkins CI/CD pipeline for Task Manager API.

## What Does the Pipeline Do?

```
Code → Build → Test → Package → Docker Image → Deploy
```

**Stages:**
1. Checkout code from Git
2. Build with Maven
3. Run unit tests
4. Code quality checks
5. Package JAR
6. Build Docker image
7. Push to registry
8. Deploy to K8s (Dev → Staging → Prod)

---

## Prerequisites

### 1. Jenkins Installation

```bash
# Using Docker
docker run -d \
  --name jenkins \
  -p 8080:8080 \
  -p 50000:50000 \
  -v jenkins_home:/var/jenkins_home \
  jenkins/jenkins:lts
```

### 2. Required Plugins

Install these via Jenkins → Manage Jenkins → Plugins:

- Docker Pipeline
- Kubernetes CLI
- Git
- Maven Integration
- Pipeline
- Credentials Binding

### 3. Configure Tools

**Jenkins → Global Tool Configuration:**

- **Maven**: Add Maven 3.8
- **JDK**: Add JDK 11
- **Docker**: Configure Docker

---

## Setup Credentials

### Docker Registry

```
Jenkins → Credentials → Add Credentials
Kind: Username with password
ID: docker-credentials
Username: your-dockerhub-username
Password: your-dockerhub-token
```

### Kubernetes

```
Jenkins → Credentials → Add Credentials
Kind: Secret file
ID: kubeconfig
File: Upload your kubeconfig file
```

### GitHub

```
Jenkins → Credentials → Add Credentials
Kind: SSH Username with private key
ID: github-ssh
Username: git
Private Key: Enter directly (paste your private key)
```

---

## Create Jenkins Pipeline

### Method 1: Jenkinsfile in Repo (Recommended)

1. Create `Jenkinsfile` in root of repository (already done!)
2. Jenkins → New Item → Pipeline
3. Configure:
   - Name: `task-manager-pipeline`
   - Pipeline from SCM
   - SCM: Git
   - Repository URL: `https://github.com/your-org/task-manager-api.git`
   - Script Path: `Jenkinsfile`

### Method 2: Pipeline Script

Copy the Jenkinsfile content directly into Jenkins UI.

---

## Understanding the Pipeline

### Stage 1: Checkout

```groovy
stage('Checkout') {
    steps {
        checkout scm
    }
}
```

Pulls latest code from Git.

### Stage 2: Build

```groovy
stage('Build') {
    steps {
        sh 'mvn clean compile'
    }
}
```

Compiles Java code.

### Stage 3: Test

```groovy
stage('Unit Tests') {
    steps {
        sh 'mvn test'
    }
    post {
        always {
            junit '**/target/surefire-reports/*.xml'
        }
    }
}
```

Runs tests and publishes results.

### Stage 4: Package

```groovy
stage('Package') {
    steps {
        sh 'mvn package -DskipTests'
    }
}
```

Creates JAR file.

### Stage 5: Docker Build

```groovy
stage('Build Docker Image') {
    steps {
        script {
            docker.build("task-manager-api:${BUILD_NUMBER}")
        }
    }
}
```

Builds Docker image with build number tag.

### Stage 6: Deploy

```groovy
stage('Deploy to Dev') {
    steps {
        sh """
            kubectl set image deployment/task-manager-api \
                task-manager-api=task-manager-api:${BUILD_NUMBER} \
                -n task-manager-dev
        """
    }
}
```

Deploys to Kubernetes.

---

## Customizing the Pipeline

### Add SonarQube

```groovy
stage('Code Quality') {
    steps {
        withSonarQubeEnv('SonarQube') {
            sh 'mvn sonar:sonar'
        }
    }
}
```

### Add Slack Notifications

```groovy
post {
    success {
        slackSend channel: '#deployments',
                  message: "Build ${BUILD_NUMBER} succeeded!"
    }
    failure {
        slackSend channel: '#deployments',
                  message: "Build ${BUILD_NUMBER} failed!"
    }
}
```

### Add Security Scanning

```groovy
stage('Security Scan') {
    steps {
        sh 'mvn org.owasp:dependency-check-maven:check'
    }
}
```

---

## Multi-Branch Pipeline

For better Git workflow:

1. Jenkins → New Item → Multibranch Pipeline
2. Configure:
   - Branch Sources: Git
   - Repository URL
   - Credentials
3. Scan Repository

**Branch Behavior:**
- `develop` → Deploy to Dev
- `main` → Deploy to Staging  
- Tags (`v*`) → Deploy to Prod

Update Jenkinsfile:

```groovy
stage('Deploy') {
    steps {
        script {
            if (env.BRANCH_NAME == 'develop') {
                sh 'kubectl apply -f k8s/ -n dev'
            } else if (env.BRANCH_NAME == 'main') {
                sh 'kubectl apply -f k8s/ -n staging'
            } else if (env.TAG_NAME) {
                input message: 'Deploy to Production?'
                sh 'kubectl apply -f k8s/ -n production'
            }
        }
    }
}
```

---

## Webhook Setup

### GitHub Webhook

1. Go to GitHub repo → Settings → Webhooks
2. Add webhook:
   - URL: `http://your-jenkins-url/github-webhook/`
   - Content type: `application/json`
   - Events: Push, Pull Request

3. In Jenkins:
   - Pipeline → Configure
   - Build Triggers → GitHub hook trigger

---

## Environment Variables

Set in `Jenkinsfile`:

```groovy
environment {
    DOCKER_REGISTRY = 'docker.io'
    APP_NAME = 'task-manager-api'
    K8S_NAMESPACE = 'task-manager'
}
```

Or in Jenkins UI:
- Jenkins → Configure System → Global properties

---

## Parallel Stages

Speed up pipeline:

```groovy
stage('Tests') {
    parallel {
        stage('Unit Tests') {
            steps {
                sh 'mvn test'
            }
        }
        stage('Integration Tests') {
            steps {
                sh 'mvn verify'
            }
        }
        stage('Security Scan') {
            steps {
                sh 'mvn dependency-check:check'
            }
        }
    }
}
```

---

## Troubleshooting

### Build Fails

```bash
# Check console output
Jenkins → Build #X → Console Output

# Common issues:
# - Maven not found: Configure in Global Tool Configuration
# - Docker permission denied: Add jenkins user to docker group
# - Git authentication failed: Check credentials
```

### Docker Push Fails

```bash
# Test manually
docker login
docker push task-manager-api:latest

# If works, check Jenkins credentials
```

### Kubernetes Deploy Fails

```bash
# Test kubeconfig
kubectl get nodes --kubeconfig=/path/to/kubeconfig

# Check Jenkins credentials and plugin
```

---

## Best Practices

1. **Use Stages Wisely**
   - Each stage should have one clear purpose
   - Keep stages small and focused

2. **Fail Fast**
   - Put quick checks first (lint, compile)
   - Slow tests later (integration, e2e)

3. **Artifact Management**
   ```groovy
   post {
       always {
           archiveArtifacts artifacts: '**/target/*.jar'
       }
   }
   ```

4. **Clean Workspace**
   ```groovy
   post {
       always {
           cleanWs()
       }
   }
   ```

5. **Use Shared Libraries**
   - Create reusable pipeline code
   - Store common functions

---

## Complete Pipeline Example

```groovy
pipeline {
    agent any
    
    tools {
        maven 'Maven-3.8'
        jdk 'JDK-11'
    }
    
    stages {
        stage('Build') {
            steps {
                sh 'mvn clean package -DskipTests'
            }
        }
        
        stage('Test') {
            parallel {
                stage('Unit') {
                    steps {
                        sh 'mvn test'
                    }
                }
                stage('Integration') {
                    steps {
                        sh 'mvn verify -DskipUnitTests'
                    }
                }
            }
        }
        
        stage('Docker') {
            steps {
                script {
                    docker.build("task-manager-api:${BUILD_NUMBER}")
                }
            }
        }
        
        stage('Deploy') {
            steps {
                sh """
                    helm upgrade --install task-manager \
                        ./helm/task-manager \
                        --set image.tag=${BUILD_NUMBER}
                """
            }
        }
    }
    
    post {
        success {
            echo 'Pipeline succeeded!'
        }
        failure {
            echo 'Pipeline failed!'
        }
    }
}
```

---

## Next Steps

- Set up automated testing
- Add security scanning
- Implement blue-green deployment
- Configure monitoring alerts

---

**Remember:** Test your pipeline in a dev environment first!
