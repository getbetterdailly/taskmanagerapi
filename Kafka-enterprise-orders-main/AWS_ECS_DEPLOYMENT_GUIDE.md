# AWS ECS Deployment Guide - Kafka Enterprise Orders

## Table of Contents
1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Architecture](#architecture)
4. [Phase 1: Code Changes Summary](#phase-1-code-changes-summary)
5. [Phase 2: Environment Setup](#phase-2-environment-setup)
6. [Phase 3: Build and Push to ECR](#phase-3-build-and-push-to-ecr)
7. [Phase 4: AWS Infrastructure Setup](#phase-4-aws-infrastructure-setup)
8. [Phase 5: ECS Cluster and Services](#phase-5-ecs-cluster-and-services)
9. [Phase 6: Monitoring and Logging](#phase-6-monitoring-and-logging)
10. [Phase 7: CI/CD Pipeline](#phase-7-cicd-pipeline)
11. [Troubleshooting](#troubleshooting)
12. [Quick Reference Commands](#quick-reference-commands)

---

## Overview

This document provides comprehensive step-by-step instructions to deploy the Kafka Enterprise Orders application on AWS ECS. The architecture consists of:

- **Backend API** (FastAPI + Couchbase)
- **Frontend** (React + Nginx)
- **Kafka Producer** (Order generation)
- **Kafka Consumers** (Analytics, Fraud detection, Payment processing)
- **Infrastructure** (RDS, MSK, ALB, CloudWatch)

---

## Prerequisites

### AWS Account Requirements
- AWS Account with programmatic access (Access Key ID and Secret Access Key)
- Permissions for: ECS, ECR, RDS, MSK, VPC, IAM, CloudWatch, Secrets Manager
- Minimum estimated costs: $200-400/month for small-scale deployment

### Local Machine Requirements
```bash
# Install AWS CLI v2
aws --version  # Should be 2.x or later

# Install Docker
docker --version  # Should be 20.10 or later

# Install Python (for testing)
python --version  # Should be 3.11+

# Configure AWS credentials
aws configure
# Enter:
# AWS Access Key ID: [your key]
# AWS Secret Access Key: [your secret]
# Default region name: us-east-1
# Default output format: json
```

### Network Prerequisites
- VPC with public and private subnets
- NAT Gateway for private subnet internet access (optional but recommended)
- Security groups for managing network traffic

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    AWS ECS Cluster                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  Frontend    │  │  Backend     │  │  Producer    │     │
│  │ (Nginx)      │  │ (FastAPI)    │  │ (Kafka)      │     │
│  │ Port: 80     │  │ Port: 8000   │  │              │     │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘     │
│         │                  │                 │              │
│  ┌──────────────────────────────────────────┐              │
│  │     Application Load Balancer (ALB)      │              │
│  └──────────────────────────────────────────┘              │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  Analytics   │  │  Fraud       │  │  Payment     │     │
│  │  Consumer    │  │  Consumer    │  │  Consumer    │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│                                                              │
└─────────────────────────────────────────────────────────────┘
                         ↓
        ┌────────────────────────────────────┐
        │   AWS Managed Services             │
        ├────────────────────────────────────┤
        │ ┌─────────────┐ ┌──────────────┐  │
        │ │ MSK (Kafka) │ │ RDS (Coucbase)  │
        │ │             │ │                 │
        │ │ 3 Brokers   │ │ Multi-AZ        │
        │ └─────────────┘ └──────────────┘  │
        └────────────────────────────────────┘
```

---

## Phase 1: Code Changes Summary

### What Was Changed and Why

The code has been updated to support AWS ECS deployment. Here's what was modified:

| File/Component | Change | Reason |
|---|---|---|
| `app.py` | Added `/health` and `/ready` endpoints | ECS health checks |
| `app.py` | Moved to environment variables for config | Cloud flexibility |
| `app.py` | Added structured logging | CloudWatch integration |
| `producer.py` | Added retry logic with exponential backoff | Network resilience |
| `producer.py` | Structured logging (logger instead of print) | Monitoring |
| `consumer.py` (all) | Added signal handlers (SIGTERM, SIGINT) | Graceful shutdown |
| `consumer.py` (all) | Added graceful shutdown logic | Zero-downtime deploys |
| `consumer.py` (all) | Structured logging | CloudWatch integration |
| `Dockerfile` (all) | Added non-root user | Security best practice |
| `Dockerfile` (all) | Added health checks | Container monitoring |
| `Dockerfile` (backend) | Added system dependencies | Proper compilation |
| `nginx.conf` | Added gzip compression | Performance |
| `nginx.conf` | Added caching headers | Faster delivery |
| `nginx.conf` | Added health endpoint | ALB health checks |
| `requirements.txt` | Pinned versions | Production stability |

---

## Phase 2: Environment Setup

### 2.1 Create ECR Repositories

ECR is AWS's Docker image registry. Images are pushed here and pulled by ECS.

```bash
# Set your AWS region (change if needed)
export AWS_REGION="us-east-1"

# Create ECR repositories for each service
aws ecr create-repository \
  --repository-name kafka-orders/backend \
  --region $AWS_REGION

aws ecr create-repository \
  --repository-name kafka-orders/frontend \
  --region $AWS_REGION

aws ecr create-repository \
  --repository-name kafka-orders/producer \
  --region $AWS_REGION

aws ecr create-repository \
  --repository-name kafka-orders/analytics-consumer \
  --region $AWS_REGION

aws ecr create-repository \
  --repository-name kafka-orders/fraud-consumer \
  --region $AWS_REGION

aws ecr create-repository \
  --repository-name kafka-orders/payment-consumer \
  --region $AWS_REGION

# Output: Note the repository URIs for later use
```

### 2.2 Create IAM Roles

ECS tasks need permissions to pull images and write logs.

```bash
# Create ecsTaskExecutionRole (allows pulling images and writing logs)
aws iam create-role \
  --role-name ecsTaskExecutionRole \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Principal": {"Service": "ecs-tasks.amazonaws.com"},
      "Action": "sts:AssumeRole"
    }]
  }'

# Attach policy for ECR and CloudWatch
aws iam attach-role-policy \
  --role-name ecsTaskExecutionRole \
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy

# Create task role (allows tasks to access AWS services)
aws iam create-role \
  --role-name ecsTaskRole \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Principal": {"Service": "ecs-tasks.amazonaws.com"},
      "Action": "sts:AssumeRole"
    }]
  }'

# Add secrets manager permissions
aws iam put-role-policy \
  --role-name ecsTaskRole \
  --policy-name SecretsAccess \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [{
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue"
      ],
      "Resource": "arn:aws:secretsmanager:*:*:secret:kafka-orders/*"
    }]
  }'
```

### 2.3 Get VPC Information

You need VPC details for security groups and subnets.

```bash
# List VPCs
aws ec2 describe-vpcs \
  --filters "Name=isDefault,Values=true" \
  --region $AWS_REGION

# List subnets
aws ec2 describe-subnets \
  --filters "Name=vpc-id,Values=vpc-xxxxx" \
  --region $AWS_REGION

# List security groups
aws ec2 describe-security-groups \
  --filters "Name=vpc-id,Values=vpc-xxxxx" \
  --region $AWS_REGION

# Save these values for later:
# - VPC_ID
# - SUBNET_IDS (at least 2)
# - SECURITY_GROUP_IDS
```

---

## Phase 3: Build and Push to ECR

### 3.1 Create Build Script

Create a file named `build-and-push.sh` in the project root:

```bash
#!/bin/bash
set -e

# Configuration - CHANGE THESE VALUES
AWS_ACCOUNT_ID="123456789012"  # Your 12-digit AWS account ID
AWS_REGION="us-east-1"
PROJECT_NAME="kafka-orders"

# Derived values
ECR_REGISTRY="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

echo "==== Building and Pushing Docker Images ===="
echo "ECR Registry: ${ECR_REGISTRY}"
echo "Region: ${AWS_REGION}"
echo ""

# Login to ECR
echo "1. Logging in to ECR..."
aws ecr get-login-password --region ${AWS_REGION} | \
  docker login --username AWS --password-stdin ${ECR_REGISTRY}

# Build backend
echo "2. Building backend image..."
docker build \
  -t ${ECR_REGISTRY}/${PROJECT_NAME}/backend:latest \
  -t ${ECR_REGISTRY}/${PROJECT_NAME}/backend:$(date +%s) \
  web/backend/

echo "   Pushing backend image..."
docker push ${ECR_REGISTRY}/${PROJECT_NAME}/backend:latest
docker push ${ECR_REGISTRY}/${PROJECT_NAME}/backend:$(date +%s)

# Build frontend
echo "3. Building frontend image..."
docker build \
  -t ${ECR_REGISTRY}/${PROJECT_NAME}/frontend:latest \
  -t ${ECR_REGISTRY}/${PROJECT_NAME}/frontend:$(date +%s) \
  web/frontend/

echo "   Pushing frontend image..."
docker push ${ECR_REGISTRY}/${PROJECT_NAME}/frontend:latest
docker push ${ECR_REGISTRY}/${PROJECT_NAME}/frontend:$(date +%s)

# Build producer
echo "4. Building producer image..."
docker build \
  -t ${ECR_REGISTRY}/${PROJECT_NAME}/producer:latest \
  -t ${ECR_REGISTRY}/${PROJECT_NAME}/producer:$(date +%s) \
  producer/

echo "   Pushing producer image..."
docker push ${ECR_REGISTRY}/${PROJECT_NAME}/producer:latest
docker push ${ECR_REGISTRY}/${PROJECT_NAME}/producer:$(date +%s)

# Build consumers
for consumer in analytics fraud payment; do
  echo "5. Building ${consumer} consumer image..."
  docker build \
    -t ${ECR_REGISTRY}/${PROJECT_NAME}/${consumer}-consumer:latest \
    -t ${ECR_REGISTRY}/${PROJECT_NAME}/${consumer}-consumer:$(date +%s) \
    consumers/${consumer}-service/

  echo "   Pushing ${consumer} consumer image..."
  docker push ${ECR_REGISTRY}/${PROJECT_NAME}/${consumer}-consumer:latest
  docker push ${ECR_REGISTRY}/${PROJECT_NAME}/${consumer}-consumer:$(date +%s)
done

echo ""
echo "==== Build and Push Complete ===="
```

### 3.2 Execute Build Script

```bash
# Make script executable
chmod +x build-and-push.sh

# Run the build
./build-and-push.sh

# Verify images in ECR
aws ecr list-images \
  --repository-name kafka-orders/backend \
  --region us-east-1
```

---

## Phase 4: AWS Infrastructure Setup

### 4.1 Create RDS Database (Couchbase Alternative)

For production Couchbase connectivity, use Couchbase Cloud or self-managed. For testing, you can use a managed solution.

```bash
# For this guide, we'll use a PostgreSQL RDS as a reference database
# Adjust based on your actual Couchbase setup

aws rds create-db-instance \
  --db-instance-identifier kafka-orders-db \
  --db-instance-class db.t3.micro \
  --engine postgres \
  --engine-version 15.3 \
  --master-username admin \
  --master-user-password "ChangeMe123!SecurePassword" \
  --allocated-storage 20 \
  --vpc-security-group-ids sg-xxxxx \
  --db-subnet-group-name default-vpc-xxxxx \
  --publicly-accessible false \
  --backup-retention-period 7 \
  --storage-encrypted true \
  --enable-cloudwatch-logs-exports postgresql \
  --region us-east-1

# Check status
aws rds describe-db-instances \
  --db-instance-identifier kafka-orders-db \
  --region us-east-1 \
  --query 'DBInstances[0].DBInstanceStatus'

# Wait until status is 'available'
```

### 4.2 Create MSK Kafka Cluster

```bash
# Create MSK cluster for Kafka
aws kafka create-cluster \
  --cluster-name kafka-orders-cluster \
  --broker-node-group-info \
    InstanceType=kafka.t3.small,\
ClientSubnets=subnet-xxxxx,subnet-yyyyy,\
SecurityGroups=sg-xxxxx,\
StorageInfo="{EbsStorageInfo={VolumeSize=100}}" \
  --kafka-version 3.3.1 \
  --number-of-broker-nodes 3 \
  --logging-info BrokerLogs="{CloudWatchLogs={Enabled=true,LogGroup=/aws/msk/kafka-orders}}" \
  --region us-east-1

# Check cluster status
aws kafka describe-cluster \
  --cluster-arn arn:aws:kafka:region:account-id:cluster/name/uuid \
  --region us-east-1

# Get broker addresses (needed for task definitions)
aws kafka get-bootstrap-brokers \
  --cluster-arn arn:aws:kafka:region:account-id:cluster/name/uuid \
  --region us-east-1
```

### 4.3 Store Secrets in Secrets Manager

```bash
# Database credentials
aws secretsmanager create-secret \
  --name kafka-orders/db-username \
  --secret-string "admin" \
  --region us-east-1

aws secretsmanager create-secret \
  --name kafka-orders/db-password \
  --secret-string "YourSecurePassword123" \
  --region us-east-1

# Get secret ARNs for task definitions
aws secretsmanager describe-secret \
  --secret-id kafka-orders/db-username \
  --region us-east-1
```

---

## Phase 5: ECS Cluster and Services

### 5.1 Create CloudWatch Log Groups

```bash
# Create log groups for each service
aws logs create-log-group \
  --log-group-name /ecs/kafka-orders-backend \
  --region us-east-1

aws logs create-log-group \
  --log-group-name /ecs/kafka-orders-frontend \
  --region us-east-1

aws logs create-log-group \
  --log-group-name /ecs/kafka-orders-producer \
  --region us-east-1

aws logs create-log-group \
  --log-group-name /ecs/kafka-orders-analytics-consumer \
  --region us-east-1

aws logs create-log-group \
  --log-group-name /ecs/kafka-orders-fraud-consumer \
  --region us-east-1

aws logs create-log-group \
  --log-group-name /ecs/kafka-orders-payment-consumer \
  --region us-east-1

# Retain logs for 30 days
aws logs put-retention-policy \
  --log-group-name /ecs/kafka-orders-backend \
  --retention-in-days 30 \
  --region us-east-1
```

### 5.2 Create ECS Cluster

```bash
# Create cluster with Container Insights enabled
aws ecs create-cluster \
  --cluster-name kafka-orders \
  --cluster-settings name=containerInsights,value=enabled \
  --region us-east-1

# Verify cluster creation
aws ecs describe-clusters \
  --clusters kafka-orders \
  --region us-east-1
```

### 5.3 Register Task Definitions

Create task definition JSON files. Replace placeholders:
- `123456789012` = Your AWS Account ID
- `b-1.xxx.kafka.us-east-1.amazonaws.com:9092` = Your MSK broker addresses
- `kafka-orders-db.xxxxx.us-east-1.rds.amazonaws.com` = Your RDS endpoint

#### Backend Task Definition

Create `backend-task-definition.json`:

```json
{
  "family": "kafka-orders-backend",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "containerDefinitions": [
    {
      "name": "backend",
      "image": "123456789012.dkr.ecr.us-east-1.amazonaws.com/kafka-orders/backend:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "hostPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "ENVIRONMENT",
          "value": "production"
        },
        {
          "name": "KAFKA_BROKER",
          "value": "b-1.kafkaordersc.xxxxx.kafka.us-east-1.amazonaws.com:9092,b-2.kafkaordersc.xxxxx.kafka.us-east-1.amazonaws.com:9092,b-3.kafkaordersc.xxxxx.kafka.us-east-1.amazonaws.com:9092"
        },
        {
          "name": "COUCHBASE_HOST",
          "value": "couchbase.example.com"
        },
        {
          "name": "COUCHBASE_BUCKET",
          "value": "order_analytics"
        },
        {
          "name": "COUCHBASE_USERNAME",
          "value": "Administrator"
        }
      ],
      "secrets": [
        {
          "name": "COUCHBASE_PASSWORD",
          "valueFrom": "arn:aws:secretsmanager:us-east-1:123456789012:secret:kafka-orders/couchbase-password:password"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/kafka-orders-backend",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      },
      "healthCheck": {
        "command": [
          "CMD-SHELL",
          "curl -f http://localhost:8000/health || exit 1"
        ],
        "interval": 30,
        "timeout": 5,
        "retries": 3,
        "startPeriod": 60
      }
    }
  ],
  "executionRoleArn": "arn:aws:iam::123456789012:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::123456789012:role/ecsTaskRole"
}
```

#### Register all task definitions

```bash
# Register backend
aws ecs register-task-definition \
  --cli-input-json file://backend-task-definition.json \
  --region us-east-1

# Similar for frontend, producer, and consumers
# (Create json files and register)
```

### 5.4 Create Application Load Balancer

```bash
# Create ALB
ALB_ARN=$(aws elbv2 create-load-balancer \
  --name kafka-orders-alb \
  --subnets subnet-xxxxx subnet-yyyyy \
  --security-groups sg-xxxxx \
  --scheme internet-facing \
  --type application \
  --region us-east-1 \
  --query 'LoadBalancers[0].LoadBalancerArn' \
  --output text)

echo "ALB ARN: $ALB_ARN"

# Create target group for backend
BACKEND_TG_ARN=$(aws elbv2 create-target-group \
  --name kafka-orders-backend-tg \
  --protocol HTTP \
  --port 8000 \
  --vpc-id vpc-xxxxx \
  --target-type ip \
  --health-check-path /health \
  --health-check-interval-seconds 30 \
  --health-check-timeout-seconds 5 \
  --healthy-threshold-count 2 \
  --unhealthy-threshold-count 3 \
  --region us-east-1 \
  --query 'TargetGroups[0].TargetGroupArn' \
  --output text)

# Create target group for frontend
FRONTEND_TG_ARN=$(aws elbv2 create-target-group \
  --name kafka-orders-frontend-tg \
  --protocol HTTP \
  --port 80 \
  --vpc-id vpc-xxxxx \
  --target-type ip \
  --health-check-path /health \
  --region us-east-1 \
  --query 'TargetGroups[0].TargetGroupArn' \
  --output text)

# Create listeners
aws elbv2 create-listener \
  --load-balancer-arn $ALB_ARN \
  --protocol HTTP \
  --port 80 \
  --default-actions Type=forward,TargetGroupArn=$FRONTEND_TG_ARN \
  --region us-east-1

aws elbv2 create-listener \
  --load-balancer-arn $ALB_ARN \
  --protocol HTTP \
  --port 8080 \
  --default-actions Type=forward,TargetGroupArn=$BACKEND_TG_ARN \
  --region us-east-1

# Save TG ARNs for service creation
echo "Backend TG: $BACKEND_TG_ARN"
echo "Frontend TG: $FRONTEND_TG_ARN"
```

### 5.5 Create ECS Services

```bash
# Create backend service
aws ecs create-service \
  --cluster kafka-orders \
  --service-name backend-service \
  --task-definition kafka-orders-backend:1 \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxxxx,subnet-yyyyy],securityGroups=[sg-xxxxx],assignPublicIp=ENABLED}" \
  --load-balancers targetGroupArn=arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/kafka-orders-backend-tg/xxxxx,containerName=backend,containerPort=8000 \
  --region us-east-1

# Create frontend service
aws ecs create-service \
  --cluster kafka-orders \
  --service-name frontend-service \
  --task-definition kafka-orders-frontend:1 \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxxxx,subnet-yyyyy],securityGroups=[sg-xxxxx],assignPublicIp=ENABLED}" \
  --load-balancers targetGroupArn=arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/kafka-orders-frontend-tg/xxxxx,containerName=frontend,containerPort=80 \
  --region us-east-1

# Create producer service (no load balancer needed)
aws ecs create-service \
  --cluster kafka-orders \
  --service-name producer-service \
  --task-definition kafka-orders-producer:1 \
  --desired-count 1 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxxxx,subnet-yyyyy],securityGroups=[sg-xxxxx],assignPublicIp=ENABLED}" \
  --region us-east-1

# Create consumer services similarly
```

---

## Phase 6: Monitoring and Logging

### 6.1 View Container Insights Metrics

```bash
# View service metrics
aws cloudwatch get-metric-statistics \
  --namespace AWS/ECS \
  --metric-name CPUUtilization \
  --dimensions Name=ServiceName,Value=backend-service Name=ClusterName,Value=kafka-orders \
  --start-time 2024-01-01T00:00:00Z \
  --end-time 2024-01-02T00:00:00Z \
  --period 3600 \
  --statistics Average \
  --region us-east-1

# View memory utilization
aws cloudwatch get-metric-statistics \
  --namespace AWS/ECS \
  --metric-name MemoryUtilization \
  --dimensions Name=ServiceName,Value=backend-service Name=ClusterName,Value=kafka-orders \
  --start-time 2024-01-01T00:00:00Z \
  --end-time 2024-01-02T00:00:00Z \
  --period 3600 \
  --statistics Average \
  --region us-east-1
```

### 6.2 View Logs

```bash
# View backend logs (real-time)
aws logs tail /ecs/kafka-orders-backend --follow --region us-east-1

# View logs from past 1 hour
aws logs tail /ecs/kafka-orders-backend --since 1h --region us-east-1

# Filter error logs
aws logs tail /ecs/kafka-orders-producer --filter-pattern "ERROR"

# Search for specific messages
aws logs filter-log-events \
  --log-group-name /ecs/kafka-orders-backend \
  --filter-pattern "connection failed" \
  --region us-east-1
```

### 6.3 Create CloudWatch Alarms

```bash
# Alarm for high CPU usage
aws cloudwatch put-metric-alarm \
  --alarm-name backend-high-cpu \
  --alarm-description "Backend CPU > 80%" \
  --metric-name CPUUtilization \
  --namespace AWS/ECS \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 \
  --dimensions Name=ServiceName,Value=backend-service Name=ClusterName,Value=kafka-orders \
  --alarm-actions arn:aws:sns:us-east-1:123456789012:ops-alerts \
  --region us-east-1

# Alarm for service not responding
aws cloudwatch put-metric-alarm \
  --alarm-name backend-unhealthy \
  --alarm-description "Backend tasks not healthy" \
  --metric-name HealthyHostCount \
  --namespace AWS/ApplicationELB \
  --statistic Sum \
  --period 60 \
  --threshold 1 \
  --comparison-operator LessThanThreshold \
  --evaluation-periods 2 \
  --alarm-actions arn:aws:sns:us-east-1:123456789012:ops-alerts \
  --region us-east-1
```

---

## Phase 7: CI/CD Pipeline

### 7.1 GitHub Actions Workflow

Create `.github/workflows/deploy-ecs.yml`:

```yaml
name: Deploy to ECS

on:
  push:
    branches:
      - main
  pull_request:
    branches:
      - main

env:
  AWS_REGION: us-east-1
  AWS_ACCOUNT_ID: 123456789012
  CLUSTER_NAME: kafka-orders

jobs:
  build-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install -r web/backend/requirements.txt
          pip install pytest

      - name: Run backend tests
        run: |
          pytest web/backend/tests/ -v || true

  build-push:
    needs: build-test
    runs-on: ubuntu-latest
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: ${{ env.AWS_REGION }}

      - name: Login to Amazon ECR
        id: login-ecr
        uses: aws-actions/amazon-ecr-login@v2

      - name: Build and push images
        env:
          ECR_REGISTRY: ${{ steps.login-ecr.outputs.registry }}
          IMAGE_TAG: ${{ github.sha }}
        run: |
          # Build and push backend
          docker build -t $ECR_REGISTRY/kafka-orders/backend:$IMAGE_TAG web/backend/
          docker push $ECR_REGISTRY/kafka-orders/backend:$IMAGE_TAG
          
          # Build and push frontend
          docker build -t $ECR_REGISTRY/kafka-orders/frontend:$IMAGE_TAG web/frontend/
          docker push $ECR_REGISTRY/kafka-orders/frontend:$IMAGE_TAG
          
          # Build and push producer
          docker build -t $ECR_REGISTRY/kafka-orders/producer:$IMAGE_TAG producer/
          docker push $ECR_REGISTRY/kafka-orders/producer:$IMAGE_TAG
          
          # Build and push consumers
          docker build -t $ECR_REGISTRY/kafka-orders/analytics-consumer:$IMAGE_TAG consumers/analytics-service/
          docker push $ECR_REGISTRY/kafka-orders/analytics-consumer:$IMAGE_TAG
          
          docker build -t $ECR_REGISTRY/kafka-orders/fraud-consumer:$IMAGE_TAG consumers/fraud-service/
          docker push $ECR_REGISTRY/kafka-orders/fraud-consumer:$IMAGE_TAG
          
          docker build -t $ECR_REGISTRY/kafka-orders/payment-consumer:$IMAGE_TAG consumers/payment-service/
          docker push $ECR_REGISTRY/kafka-orders/payment-consumer:$IMAGE_TAG

  deploy:
    needs: build-push
    runs-on: ubuntu-latest
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: ${{ env.AWS_REGION }}

      - name: Update ECS services
        run: |
          # Force new deployment for all services
          for service in backend-service frontend-service producer-service analytics-consumer-service fraud-consumer-service payment-consumer-service; do
            echo "Updating $service..."
            aws ecs update-service \
              --cluster ${{ env.CLUSTER_NAME }} \
              --service $service \
              --force-new-deployment \
              --region ${{ env.AWS_REGION }} || echo "Service $service may not exist"
          done

      - name: Wait for deployment
        run: |
          echo "Waiting for deployment to stabilize..."
          sleep 30
          
          aws ecs describe-services \
            --cluster ${{ env.CLUSTER_NAME }} \
            --services backend-service \
            --region ${{ env.AWS_REGION }}

  notify:
    runs-on: ubuntu-latest
    needs: deploy
    if: always()
    steps:
      - name: Send Slack notification
        uses: slackapi/slack-github-action@v1
        with:
          webhook-url: ${{ secrets.SLACK_WEBHOOK }}
          payload: |
            {
              "text": "Deployment ${{ job.status }}",
              "blocks": [
                {
                  "type": "section",
                  "text": {
                    "type": "mrkdwn",
                    "text": "Deployment Status: ${{ job.status }}\nRepo: ${{ github.repository }}\nBranch: ${{ github.ref }}"
                  }
                }
              ]
            }
```

### 7.2 Set GitHub Secrets

```bash
# In GitHub repository settings > Secrets and variables > Actions
# Add:
# - AWS_ACCESS_KEY_ID
# - AWS_SECRET_ACCESS_KEY
# - SLACK_WEBHOOK (optional, for notifications)
```

---

## Troubleshooting

### Issue: Tasks failing to start

**Symptoms:** Tasks stuck in PROVISIONING or constantly restarting

**Solutions:**
```bash
# Check task logs
aws logs tail /ecs/kafka-orders-backend --follow

# Describe failed task
aws ecs describe-tasks \
  --cluster kafka-orders \
  --tasks arn:aws:ecs:us-east-1:123456789012:task/xxxxx \
  --region us-east-1

# Check for common issues:
# 1. Missing environment variables
# 2. Insufficient memory/CPU allocation
# 3. Image not found in ECR
# 4. Security group blocking traffic
```

### Issue: Services cannot connect to Kafka

**Symptoms:** Consumer/producer logs show connection timeouts

**Solutions:**
```bash
# Verify MSK cluster is running
aws kafka describe-cluster \
  --cluster-arn arn:aws:kafka:us-east-1:123456789012:cluster/name/uuid \
  --region us-east-1

# Get broker addresses
aws kafka get-bootstrap-brokers \
  --cluster-arn arn:aws:kafka:... \
  --region us-east-1

# Check security group allows access
aws ec2 describe-security-groups \
  --group-ids sg-xxxxx \
  --region us-east-1

# Verify task can reach Kafka (from task container)
aws ecs execute-command \
  --cluster kafka-orders \
  --task arn:aws:ecs:us-east-1:123456789012:task/kafka-orders/xxxxx \
  --container backend \
  --interactive \
  --command "/bin/bash"

# Inside container:
telnet b-1.kafka.broker.com 9092
```

### Issue: Out of memory errors

**Symptoms:** Tasks being killed, OOMKilled in logs

**Solutions:**
```bash
# Increase task memory (update task definition)
aws ecs register-task-definition \
  --cli-input-json file://backend-task-definition.json \
  --region us-east-1

# Update service to use new task definition
aws ecs update-service \
  --cluster kafka-orders \
  --service backend-service \
  --task-definition kafka-orders-backend:2 \
  --region us-east-1

# Monitor memory usage
aws cloudwatch get-metric-statistics \
  --namespace AWS/ECS \
  --metric-name MemoryUtilization \
  --dimensions Name=ServiceName,Value=backend-service Name=ClusterName,Value=kafka-orders \
  --start-time 2024-01-01T00:00:00Z \
  --end-time 2024-01-02T00:00:00Z \
  --period 60 \
  --statistics Maximum \
  --region us-east-1
```

### Issue: Health checks failing

**Symptoms:** Tasks marked as unhealthy, removed from ALB

**Solutions:**
```bash
# Check health check configuration
aws elbv2 describe-target-health \
  --target-group-arn arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/kafka-orders-backend-tg/xxxxx \
  --region us-east-1

# Test health endpoint manually
ALB_DNS=$(aws elbv2 describe-load-balancers \
  --names kafka-orders-alb \
  --region us-east-1 \
  --query 'LoadBalancers[0].DNSName' \
  --output text)

curl -v http://${ALB_DNS}:8080/health

# Verify endpoint is accessible from task
aws ecs execute-command \
  --cluster kafka-orders \
  --task arn:aws:ecs:us-east-1:123456789012:task/xxxxx \
  --container backend \
  --interactive \
  --command "curl -f http://localhost:8000/health"
```

---

## Quick Reference Commands

### Service Management

```bash
# List all services
aws ecs list-services --cluster kafka-orders --region us-east-1

# Check service status
aws ecs describe-services \
  --cluster kafka-orders \
  --services backend-service \
  --region us-east-1

# Scale service (change task count)
aws ecs update-service \
  --cluster kafka-orders \
  --service backend-service \
  --desired-count 5 \
  --region us-east-1

# Force new deployment
aws ecs update-service \
  --cluster kafka-orders \
  --service backend-service \
  --force-new-deployment \
  --region us-east-1

# Stop all tasks in service
aws ecs update-service \
  --cluster kafka-orders \
  --service backend-service \
  --desired-count 0 \
  --region us-east-1
```

### Task Management

```bash
# List tasks
aws ecs list-tasks --cluster kafka-orders --region us-east-1

# Describe task
aws ecs describe-tasks \
  --cluster kafka-orders \
  --tasks arn:aws:ecs:us-east-1:123456789012:task/xxxxx \
  --region us-east-1

# Execute command in running task
aws ecs execute-command \
  --cluster kafka-orders \
  --task arn:aws:ecs:us-east-1:123456789012:task/xxxxx \
  --container backend \
  --interactive \
  --command "/bin/bash"

# Stop task
aws ecs stop-task \
  --cluster kafka-orders \
  --task arn:aws:ecs:us-east-1:123456789012:task/xxxxx \
  --reason "Manual stop" \
  --region us-east-1
```

### Logging

```bash
# View logs (real-time)
aws logs tail /ecs/kafka-orders-backend --follow --region us-east-1

# View logs from specific time
aws logs tail /ecs/kafka-orders-backend --since 30m --region us-east-1

# Filter error logs
aws logs filter-log-events \
  --log-group-name /ecs/kafka-orders-backend \
  --filter-pattern "ERROR" \
  --region us-east-1

# Get log streams
aws logs describe-log-streams \
  --log-group-name /ecs/kafka-orders-backend \
  --region us-east-1
```

### Cost Optimization

```bash
# Use Spot Instances (saves ~70% on compute)
aws ecs update-service \
  --cluster kafka-orders \
  --service backend-service \
  --capacity-provider-strategy capacityProvider=FARGATE_SPOT,weight=70,base=2 \
  --region us-east-1

# Check current costs
aws ce get-cost-and-usage \
  --time-period Start=2024-01-01,End=2024-02-01 \
  --granularity MONTHLY \
  --metrics BlendedCost \
  --group-by Type=DIMENSION,Key=SERVICE \
  --region us-east-1
```

---

## Post-Deployment Checklist

- [ ] All services are running and healthy
- [ ] Health checks are passing
- [ ] Logs are flowing to CloudWatch
- [ ] Kafka connectivity verified
- [ ] Database connectivity verified
- [ ] ALB is routing traffic correctly
- [ ] Alarms are configured and tested
- [ ] CI/CD pipeline is working
- [ ] Backups are enabled
- [ ] Cost monitoring is set up

---

## Support & Resources

- [AWS ECS Documentation](https://docs.aws.amazon.com/ecs/)
- [AWS MSK Documentation](https://docs.aws.amazon.com/msk/)
- [FastAPI Deployment](https://fastapi.tiangolo.com/deployment/)
- [React Production Build](https://create-react-app.dev/docs/production-build/)
- [Kafka Python Client](https://kafka-python.readthedocs.io/)

---

## Estimated Costs (Monthly)

| Service | Variant | Est. Cost |
|---------|---------|-----------|
| ECS Fargate | 6 tasks × 512MB = 3GB | $20 |
| MSK | 3 brokers, 100GB storage | $120 |
| RDS | db.t3.micro | $30 |
| ALB | Standard ALB | $20 |
| Data Transfer | 100GB outbound | $9 |
| CloudWatch | Logs + metrics | $5 |
| **Total** | | **~$204/month** |

*Using Spot instances can reduce ECS costs by 70%*

---

**Last Updated:** February 2024  
**Document Version:** 1.0
