# Deployment Guide — Lallooji & Sons Vista Dome Platform

This repository deploys to **AWS `ap-south-1` (Mumbai)** using **GitHub Actions OIDC** (no long-lived AWS access keys).

---

## 1. AWS OIDC & IAM Role Setup

1. **Create GitHub OIDC Identity Provider in AWS IAM** (once per AWS account):
   - Provider URL: `https://token.actions.githubusercontent.com`
   - Audience: `sts.amazonaws.com`

2. **Create IAM Role** (e.g. `github-actions-rann-utsav-deploy`) with the following trust policy (replace `<AWS_ACCOUNT_ID>`, `<GITHUB_ORG>`, and `<REPO_NAME>`):

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       {
         "Effect": "Allow",
         "Principal": {
           "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
         },
         "Action": "sts:AssumeRoleWithWebIdentity",
         "Condition": {
           "StringEquals": {
             "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
           },
           "StringLike": {
             "token.actions.githubusercontent.com:sub": "repo:<GITHUB_ORG>/<REPO_NAME>:*"
           }
         }
       }
     ]
   }
   ```

3. **Attach Permissions** to the IAM Role:
   - `AmazonEC2ContainerRegistryPowerUser` (push backend images to ECR)
   - `AmazonECS_FullAccess` (run migration tasks and update ECS service)
   - Terraform provisioning permissions (VPC, RDS, ElastiCache, S3, CloudFront, ACM, Secrets Manager, IAM role/policy management, and S3/DynamoDB remote state access)

---

## 2. GitHub Repository Secrets & Environments

### Repository Secrets (`Settings → Secrets and variables → Actions`)

| Secret Name | Description |
|---|---|
| `AWS_DEPLOY_ROLE_ARN` | ARN of the AWS OIDC IAM role (e.g. `arn:aws:iam::<ACCOUNT_ID>:role/github-actions-rann-utsav-deploy`) |
| `TF_VAR_DB_PASSWORD` | Master password for Amazon RDS PostgreSQL 16 |
| `TF_VAR_S3_BUCKET_NAME` | Globally unique S3 bucket name for invoices & media |

### Optional Repository Variables (`Settings → Secrets and variables → Actions → Variables`)

| Variable Name | Default |
|---|---|
| `ECR_REPOSITORY` | `rann-utsav-production-backend` |
| `ECS_CLUSTER` | `rann-utsav-production-cluster` |
| `ECS_SERVICE` | `rann-utsav-production-backend-svc` |
| `ECS_TASK_DEFINITION` | `rann-utsav-production-backend` |

### GitHub Environment (`Settings → Environments`)

1. Create an environment named **`production`**.
2. Enable **Required reviewers** so `terraform apply` (and production backend deploys) require manual approval.

---

## 3. First-Time Bootstrap Checklist

1. **Remote State**: Create the S3 bucket and DynamoDB table referenced in `infra/terraform/backend.tf`, then uncomment the `backend "s3"` block.
2. **Provision Infrastructure**: Open a PR or run `terraform apply` to provision VPC, RDS, ElastiCache, S3/CloudFront, Secrets Manager, ECR, and ECS.
3. **Populate Secrets Manager**: Update the placeholder values in `rann-utsav-production/backend/env` (`JWT_SECRET_KEY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `SMS_API_KEY`).
4. **Seed Database**: After the first backend deploy + Alembic migration (`alembic upgrade head`), run the idempotent seed script once via ECS `run-task`:
   ```bash
   python -m app.scripts.seed
   ```
