# Lallooji & Sons — Vista Dome Tourism Experiences (Rann Utsav, Dhordo)

Production booking platform for **Lallooji & Sons — Vista Dome Tourism Experiences** at Rann Utsav, Dhordo, supporting direct guest seat booking (no guest login required), Razorpay checkout & webhooks, automatic seat-lock expiry, PDF boarding passes with QR codes, and a full Admin Operations Portal.

---

## Monorepo Structure

```text
├── backend/              # Python 3.12 + FastAPI + async SQLAlchemy 2.1 + Alembic + ReportLab
├── frontend/             # Next.js 16 (App Router) + TypeScript + Tailwind CSS
├── infra/terraform/      # AWS ap-south-1 (VPC, RDS PostgreSQL 16, ElastiCache Redis 7, S3, Secrets, ECR, ECS Fargate, ALB)
├── .github/workflows/    # GitHub Actions CI/CD (ci.yml, deploy-backend.yml, deploy-frontend.yml, terraform.yml)
├── docker-compose.yml    # Local PostgreSQL 16, Redis 7, and FastAPI backend
├── DEPLOYMENT.md         # GitHub Secrets/Variables & AWS setup guide
└── PRODUCTION_CHECKLIST.md # Pre-launch production & client UAT checklist
```

---

## Key Features

- **Guest Booking Flow (No Login Required)**:
  - Experience showcase (`/`) and interactive seat-map booking (`/book`) for **Dholavira Morning** (₹2,000 + 5% GST), **Dholavira Afternoon** (₹1,500 + 5% GST), and **White Rann Sunset** (₹450 + 5% GST) through **February 28, 2027**.
  - Direct checkout capturing **Email ID**, **10-digit Phone Number**, **Full Name**, **Age**, and **Number of Pax** with atomic 10-minute PostgreSQL `SELECT ... FOR UPDATE` seat locks and automatic APScheduler expiry.
  - Self-service ticket retrieval (`/find-ticket`) using Booking Reference + Email/Phone, and QR-coded PDF boarding passes (`/booking/confirmed`).
- **Admin Operations Portal (`/admin`)**:
  - RBAC-protected login (`/admin/login`) with `SUPER_ADMIN` and `TRAVEL_DESK` roles.
  - Live KPI & occupancy dashboard (`/admin/dashboard`).
  - Searchable bookings table with admin-authorized **Cancel & Refund** (Razorpay Online or Cash at Desk) (`/admin/bookings`).
  - Dynamic fleet & schedule management supporting Buses, Tempo Travellers, Cars, and custom vehicles (`/admin/fleet`).
  - One-click Excel (`.xlsx`) ledger, CSV export, and printable Boarding Manifest PDF (`/admin/reports`).

---

## Local Development

### 1. Start PostgreSQL 16 & Redis 7
```powershell
cp .env.example .env
docker compose up -d postgres redis
```

### 2. Backend (FastAPI)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

cd backend
alembic upgrade head
python -m app.scripts.seed
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 3. Frontend (Next.js 16)
```powershell
cd frontend
npm install
npm run dev
```
App URL: http://localhost:3000

---

## Documentation
- [Deployment Guide](DEPLOYMENT.md)
- [Production Launch Checklist](PRODUCTION_CHECKLIST.md)
