# Deployment Guide — Lallooji & Sons Vista Dome Platform

This repository deploys to **AWS `ap-south-1` (Mumbai)** using GitHub Actions.

---

## 1. GitHub Repository Secrets & Variables

### Repository Secrets (`Settings → Secrets and variables → Actions → Secrets`)

| Secret Name | Description |
|---|---|
| `AWS_ACCESS_KEY_ID` | AWS Access Key ID |
| `AWS_SECRET_ACCESS_KEY` | AWS Secret Access Key |
| `TF_VAR_DB_PASSWORD` | Master password for Amazon RDS PostgreSQL 16 (from `infra/terraform/terraform.tfvars`) |
| `TF_VAR_S3_BUCKET_NAME` | `lallooji-rann-utsav-assets-305641779054-staging` |

### Repository Variables (`Settings → Secrets and variables → Actions → Variables`)

| Variable Name | Staging Value |
|---|---|
| `ECR_REPOSITORY` | `rann-utsav-staging-backend` |
| `ECS_CLUSTER` | `rann-utsav-staging-cluster` |
| `ECS_SERVICE` | `rann-utsav-staging-backend-svc` |
| `ECS_TASK_DEFINITION` | `rann-utsav-staging-backend` |

### GitHub Environment (`Settings → Environments`)

1. Create an environment named **`production`**.
2. Enable **Required reviewers** so `terraform apply` and backend deploys require manual approval.

---

## 2. Post-Provisioning Checklist

1. **Secrets Manager**: Update `JWT_SECRET_KEY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` in `rann-utsav-staging/backend/env`.
2. **Seed Database**: After the first backend deploy + Alembic migration (`alembic upgrade head`), run the idempotent seed script once via ECS `run-task`:
   ```bash
   python -m app.scripts.seed
   ```
