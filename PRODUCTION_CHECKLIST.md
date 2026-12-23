# Production Launch Checklist — Lallooji & Sons Vista Dome Experiences

Use this checklist to move the **Lallooji & Sons — Vista Dome Tourism Experiences (Rann Utsav, Dhordo)** platform from staging showcase to customer-ready production.

---

## 1. Payments (Razorpay Live / Test Keys)

- [ ] **Update AWS Secrets Manager** (`ap-south-1` → `rann-utsav-staging/backend/env` or production secret):
  - Set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` to your real Razorpay API keys.
  - Set `RAZORPAY_WEBHOOK_SECRET` to your Razorpay webhook secret.
- [ ] **Configure Razorpay Webhook** in the Razorpay Dashboard:
  - Webhook URL: `https://<your-domain>/api/v1/webhooks/razorpay`
  - Subscribe to events: `payment.captured`, `payment.failed`.

---

## 2. Custom Domain & HTTPS (TLS)

- [ ] Point your domain (e.g. `bookings.lallooji.com`) to the Application Load Balancer DNS via Route 53 (`ALIAS`) or your DNS provider (`CNAME`).
- [ ] Provision an **ACM SSL/TLS Certificate** in `ap-south-1` and set `domain_name` in Terraform (or attach an HTTPS `443` listener on the ALB) so customers access the site over `https://` and Razorpay Live Checkout works cleanly.

---

## 3. Security & Secrets Hardening

- [ ] Set a strong random `JWT_SECRET_KEY` (48+ characters) in AWS Secrets Manager.
- [ ] Sign into `/admin/login` and replace the default Super Admin password (`admin@lallooji.com` / `ChangeMe@123`) and create individual `TRAVEL_DESK` / `SUPER_ADMIN` staff accounts.
- [ ] Restrict `CORS_ORIGINS` on the backend ECS task to your production domain (e.g. `["https://bookings.lallooji.com"]`).
- [ ] Replace AWS root access keys in GitHub Secrets with a scoped IAM user or OIDC role (`AWS_DEPLOY_ROLE_ARN`).

---

## 4. Fleet, Pricing & Schedule Verification

- [ ] Confirm seeded fleet in `/admin/fleet`:
  - `GJ18ZT5255` — Vista Dome Bus 1 (23 seats)
  - `GJ18ZT5231` — Vista Dome Bus 2 (23 seats)
- [ ] Confirm seeded experiences & pricing:
  - **Dholavira Morning**: ₹2,000 + 5% GST (`09:30` / `10:00`, Lunch at Evoke Dholavira)
  - **Dholavira Afternoon**: ₹1,500 + 5% GST (`13:30` / `14:00`, High Tea at Evoke Dholavira)
  - **White Rann Sunset**: ₹450 + 5% GST (Evening)
- [ ] Add any extra Buses, Tempo Travellers, Cars, or custom vehicles via `/admin/fleet` and assign them to dates through **February 28, 2027**.

---

## 5. CDN, Scaling & Monitoring

- [ ] Verify AWS account for **CloudFront** with AWS Support if you want CloudFront in front of your S3 bucket or ALB.
- [ ] Deploy with `environment = "production"` in Terraform (enables **Multi-AZ RDS PostgreSQL** and **deletion protection**) and set `APP_ENV=production` on ECS.
- [ ] Configure CloudWatch Alarms for ALB 5XX errors, ECS CPU/Memory, and RDS storage/connections.

---

## 6. End-to-End UAT Before Launch

- [ ] Test **Booking Flow** (`/book` → Razorpay Checkout → `/booking/confirmed` → **Download Ticket PDF**).
- [ ] Test **Find My Ticket** (`/find-ticket`) using Booking Reference + Email/Phone.
- [ ] Test **Admin Dashboard** (`/admin/dashboard`) KPIs and live occupancy bars.
- [ ] Test **Admin Bookings & Refunds** (`/admin/bookings`) including **Cancel & Refund** (Online and Cash).
- [ ] Test **Admin Reports** (`/admin/reports`): Excel (`.xlsx`) Ledger, CSV Export, and Boarding Manifest PDF.
