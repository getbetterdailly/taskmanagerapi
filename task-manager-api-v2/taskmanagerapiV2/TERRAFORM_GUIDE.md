# Terraform Infrastructure Guide

Deploy Task Manager API infrastructure on AWS using Terraform.

## What Gets Created?

**Network:**
- VPC with public and private subnets
- Internet Gateway
- Route tables

**Compute:**
- EC2 instances (Application servers)
- Application Load Balancer

**Database:**
- RDS PostgreSQL instance
- ElastiCache Redis cluster

**Security:**
- Security groups for app, RDS, Redis
- Proper network isolation

---

## Prerequisites

```bash
# Install Terraform
brew install terraform

# Or download from terraform.io

# Verify
terraform version

# Configure AWS CLI
aws configure
```

---

## Project Structure

```
terraform/aws/
├── main.tf           # Main infrastructure
├── variables.tf      # Input variables
├── outputs.tf        # Output values
├── user_data.sh      # EC2 bootstrap script
└── terraform.tfvars  # Your values (DON'T COMMIT)
```

---

## Quick Start

### 1. Create terraform.tfvars

```bash
cd terraform/aws

cat > terraform.tfvars <<EOF
aws_region = "us-east-1"
environment = "production"
key_name = "my-ec2-key"
db_password = "ChangeMe123!"
EOF
```

### 2. Initialize

```bash
terraform init
```

### 3. Plan

```bash
terraform plan
```

Review what will be created.

### 4. Apply

```bash
terraform apply
```

Type `yes` to confirm.

### 5. Get Outputs

```bash
terraform output
terraform output alb_dns_name
```

---

## Configuration

### Required Variables

```hcl
# terraform.tfvars
key_name    = "your-ec2-key-name"
db_password = "your-secure-password"
```

### Optional Variables

```hcl
aws_region     = "us-west-2"
environment    = "staging"
instance_type  = "t3.medium"
instance_count = 4
```

All variables in `variables.tf`:

| Variable | Description | Default |
|----------|-------------|---------|
| `aws_region` | AWS region | us-east-1 |
| `instance_type` | EC2 instance type | t3.small |
| `instance_count` | Number of instances | 2 |
| `db_instance_class` | RDS instance class | db.t3.micro |

---

## Understanding the Code

### VPC and Networking

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.0.0.0/16"
}

resource "aws_subnet" "public" {
  count      = 2
  vpc_id     = aws_vpc.main.id
  cidr_block = cidrsubnet(var.vpc_cidr, 8, count.index)
}
```

Creates a VPC with 2 public and 2 private subnets across AZs.

### RDS Database

```hcl
resource "aws_db_instance" "postgres" {
  identifier        = "task-manager-db"
  engine            = "postgres"
  instance_class    = var.db_instance_class
  allocated_storage = 20
  
  username = var.db_username
  password = var.db_password
}
```

### EC2 Instances

```hcl
resource "aws_instance" "app" {
  count         = var.instance_count
  ami           = data.aws_ami.ubuntu.id
  instance_type = var.instance_type
  
  user_data = templatefile("user_data.sh", {
    db_host = aws_db_instance.postgres.address
  })
}
```

---

## State Management

### Remote State (S3)

Update `main.tf`:

```hcl
terraform {
  backend "s3" {
    bucket         = "my-terraform-state"
    key            = "task-manager/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "terraform-locks"
    encrypt        = true
  }
}
```

Create S3 bucket:

```bash
aws s3 mb s3://my-terraform-state
```

Create DynamoDB table for locking:

```bash
aws dynamodb create-table \
  --table-name terraform-locks \
  --attribute-definitions AttributeName=LockID,AttributeType=S \
  --key-schema AttributeName=LockID,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST
```

---

## Workspaces

Manage multiple environments:

```bash
# Create workspace
terraform workspace new staging
terraform workspace new production

# List workspaces
terraform workspace list

# Switch workspace
terraform workspace select production

# Show current
terraform workspace show
```

---

## Modules

Organize code better:

```
terraform/
├── modules/
│   ├── vpc/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── rds/
│   └── ec2/
└── environments/
    ├── dev/
    │   └── main.tf
    └── prod/
        └── main.tf
```

---

## Useful Commands

```bash
# Format code
terraform fmt

# Validate syntax
terraform validate

# Show state
terraform show

# List resources
terraform state list

# Destroy everything
terraform destroy

# Destroy specific resource
terraform destroy -target=aws_instance.app

# Import existing resource
terraform import aws_instance.app i-1234567890abcdef0

# Refresh state
terraform refresh

# Output specific value
terraform output alb_dns_name
```

---

## Cost Optimization

### Use Smaller Instances

```hcl
variable "instance_type" {
  default = "t3.micro"  # Free tier eligible
}

variable "db_instance_class" {
  default = "db.t3.micro"  # Free tier eligible
}
```

### Use Spot Instances

```hcl
resource "aws_instance" "app" {
  instance_market_options {
    market_type = "spot"
    spot_options {
      max_price = "0.05"
    }
  }
}
```

### Auto Shutdown

Use Lambda to stop instances at night.

---

## Security Best Practices

### 1. Use Secrets Manager

```hcl
resource "aws_secretsmanager_secret" "db_password" {
  name = "task-manager-db-password"
}

resource "aws_secretsmanager_secret_version" "db_password" {
  secret_id     = aws_secretsmanager_secret.db_password.id
  secret_string = var.db_password
}
```

### 2. Restrict Access

```hcl
variable "admin_cidr_blocks" {
  default = ["YOUR_IP/32"]  # Change this!
}
```

### 3. Enable Encryption

```hcl
resource "aws_db_instance" "postgres" {
  storage_encrypted = true
  kms_key_id       = aws_kms_key.db.arn
}
```

---

## Troubleshooting

### Error: Resource Already Exists

```bash
# Import existing resource
terraform import aws_instance.app i-1234567890
```

### Error: State Lock

```bash
# Force unlock (use carefully!)
terraform force-unlock LOCK_ID
```

### Changes Not Applied

```bash
# Check state
terraform state show aws_instance.app

# Recreate resource
terraform taint aws_instance.app
terraform apply
```

---

## Multi-Environment Setup

### environments/dev/main.tf

```hcl
module "task_manager" {
  source = "../../"
  
  environment    = "dev"
  instance_type  = "t3.micro"
  instance_count = 1
}
```

### environments/prod/main.tf

```hcl
module "task_manager" {
  source = "../../"
  
  environment    = "prod"
  instance_type  = "t3.large"
  instance_count = 4
}
```

Deploy:

```bash
cd environments/dev
terraform init
terraform apply

cd ../prod
terraform init
terraform apply
```

---

## Outputs

After `terraform apply`:

```bash
# Get all outputs
terraform output

# Get specific output
terraform output app_url
terraform output rds_endpoint
terraform output ec2_public_ips
```

Access your app:

```bash
APP_URL=$(terraform output -raw app_url)
curl $APP_URL/v1/health
```

---

## Cleanup

```bash
# Destroy everything
terraform destroy

# Confirm with 'yes'
```

**Warning:** This will delete ALL resources!

---

## Integration with CI/CD

### Jenkins Pipeline

```groovy
stage('Terraform') {
    steps {
        sh '''
            cd terraform/aws
            terraform init
            terraform plan -out=tfplan
            terraform apply tfplan
        '''
    }
}
```

### GitHub Actions

```yaml
- name: Terraform Apply
  run: |
    cd terraform/aws
    terraform init
    terraform apply -auto-approve
```

---

## Best Practices

1. **Version Control**
   ```hcl
   terraform {
     required_version = ">= 1.0"
   }
   ```

2. **Use Variables**
   - Don't hardcode values
   - Use `variables.tf`

3. **Remote State**
   - Always use remote state for teams
   - Enable state locking

4. **Modules**
   - DRY principle
   - Reusable components

5. **Documentation**
   - Comment complex resources
   - README for each module

---

## Cost Estimate

Approximate monthly costs:

| Resource | Type | Cost |
|----------|------|------|
| EC2 (2x) | t3.small | $30 |
| RDS | db.t3.micro | $15 |
| ElastiCache | cache.t3.micro | $12 |
| ALB | - | $20 |
| **Total** | | **~$77/month** |

Use AWS Cost Calculator for accurate estimates.

---

## Next Steps

- Set up monitoring (CloudWatch)
- Configure auto-scaling
- Add CloudFront CDN
- Implement disaster recovery

---

**Remember:** Always run `terraform plan` before `apply`!
