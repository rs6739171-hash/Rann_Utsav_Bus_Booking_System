import { API_BASE_URL } from "./api";
import type { ExperienceCode } from "./experiences";

const ADMIN_TOKEN_KEY = "ljs_admin_token";

export function getAdminToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ADMIN_TOKEN_KEY);
}

export function setAdminToken(token: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ADMIN_TOKEN_KEY, token);
}

export function clearAdminToken(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ADMIN_TOKEN_KEY);
}

export interface AdminProfile {
  id: number;
  full_name: string;
  email: string;
  role: "SUPER_ADMIN" | "TRAVEL_DESK";
  is_active: boolean;
}

export interface VehicleOccupancyItem {
  schedule_id: number;
  trip_date: string;
  experience_code: ExperienceCode;
  experience_title: string;
  vehicle_id: number;
  vehicle_name: string;
  registration_no: string;
  vehicle_type: string;
  booked_count: number;
  total_seats: number;
  occupancy_percent: number;
}

export interface AdminDashboardResponse {
  todays_confirmed_seats: number;
  total_revenue: string;
  pending_locks: number;
  online_refunds_total: string;
  cash_refunds_total: string;
  occupancy: VehicleOccupancyItem[];
}

export interface AdminBookingRow {
  booking_id: number;
  booking_ref: string;
  trip_date: string;
  experience_code: ExperienceCode;
  experience_title: string;
  schedule_id: number;
  vehicle_id: number;
  vehicle_name: string;
  registration_no: string;
  guest_name: string;
  guest_age: number;
  guest_email: string;
  guest_phone: string;
  pax_count: number;
  seat_count: number;
  seat_numbers: string[];
  total_amount: string;
  status: string;
  created_at: string;
}

export interface VehicleRecord {
  id: number;
  vehicle_type: "BUS" | "TEMPO_TRAVELLER" | "CAR" | "OTHERS";
  custom_type_label: string | null;
  registration_no: string;
  name: string;
  total_seats: number;
  seat_numbers: string[];
  is_active: boolean;
}

async function adminFetch<T>(
  path: string,
  options: RequestInit = {},
  withAuth = true
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (withAuth) {
    const token = getAdminToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      }
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function adminLogin(
  email: string,
  password: string
): Promise<{ access_token: string; refresh_token: string; admin: AdminProfile }> {
  return adminFetch(
    "/api/v1/auth/admin/login",
    {
      method: "POST",
      body: JSON.stringify({ email, password }),
    },
    false
  );
}

export async function getAdminMe(): Promise<AdminProfile> {
  return adminFetch("/api/v1/auth/admin/me");
}

export async function getAdminDashboard(params?: {
  trip_date?: string;
  experience_code?: string;
}): Promise<AdminDashboardResponse> {
  const qs = new URLSearchParams();
  if (params?.trip_date) qs.set("trip_date", params.trip_date);
  if (params?.experience_code) qs.set("experience_code", params.experience_code);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return adminFetch(`/api/v1/admin/dashboard${suffix}`);
}

export async function getAdminBookings(params?: {
  trip_date?: string;
  experience_code?: string;
  vehicle_id?: string;
  status?: string;
  email?: string;
  phone?: string;
}): Promise<AdminBookingRow[]> {
  const qs = new URLSearchParams();
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return adminFetch(`/api/v1/admin/bookings${suffix}`);
}

export async function cancelAndRefundBooking(
  bookingId: number,
  payload: {
    refund_mode: "RAZORPAY_ONLINE" | "CASH";
    amount: number;
    reason: string;
    cash_receipt_no?: string;
  }
): Promise<{ refund_id: number; booking_status: string; status: string }> {
  return adminFetch(`/api/v1/admin/bookings/${bookingId}/cancel-refund`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getAdminVehicles(): Promise<VehicleRecord[]> {
  return adminFetch("/api/v1/admin/vehicles");
}

export async function createAdminVehiclesBulk(
  vehicles: Array<{
    vehicle_type: "BUS" | "TEMPO_TRAVELLER" | "CAR" | "OTHERS";
    custom_type_label?: string;
    registration_no: string;
    name: string;
    total_seats: number;
    seat_numbers?: string[];
  }>
): Promise<VehicleRecord[]> {
  return adminFetch("/api/v1/admin/vehicles/bulk", {
    method: "POST",
    body: JSON.stringify({ vehicles }),
  });
}

export async function toggleVehicleActive(
  vehicleId: number,
  isActive: boolean
): Promise<VehicleRecord> {
  return adminFetch(`/api/v1/admin/vehicles/${vehicleId}`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  });
}

export async function assignVehicleToDates(payload: {
  vehicle_id: number;
  experience_code: ExperienceCode;
  start_date: string;
  end_date: string;
}): Promise<{ assigned_count: number }> {
  return adminFetch("/api/v1/admin/schedules/assign-vehicle", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function downloadAdminReport(
  path: string,
  filename: string
): Promise<void> {
  const token = getAdminToken();
  const res = await fetch(`${API_BASE_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error(`Failed to download ${filename}`);
  }
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
