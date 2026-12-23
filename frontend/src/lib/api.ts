import type { ExperienceCode } from "./experiences";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface SeatMapItem {
  seat_number: string;
  status: "AVAILABLE" | "LOCKED" | "BOOKED";
}

export interface VehicleScheduleAvailability {
  schedule_id: number;
  vehicle_id: number;
  vehicle_name: string;
  vehicle_type: "BUS" | "TEMPO_TRAVELLER" | "CAR" | "OTHERS";
  custom_type_label: string | null;
  registration_no: string;
  total_seats: number;
  remaining_seats: number;
  layout_config: {
    pattern?: string;
    aisle_after_col?: number | null;
    columns?: number;
    rows?: number;
  } | null;
  seat_map: SeatMapItem[];
}

export interface AvailabilityResponse {
  trip_date: string;
  experience_code: ExperienceCode;
  experience_title: string;
  status: "AVAILABLE" | "SOLD_OUT";
  message: string | null;
  total_remaining_seats: number;
  pricing: {
    base_price: string;
    gst_percent: string;
    gst_amount: string;
    total_per_seat: string;
  };
  schedules: VehicleScheduleAvailability[];
  next_available_dates: string[];
}

export interface BookingLockResponse {
  booking_id: number;
  booking_ref: string;
  ticket_token: string;
  razorpay_order_id: string;
  razorpay_key_id: string;
  amount_paise: number;
  schedule_id: number;
  trip_date: string;
  experience_code: ExperienceCode;
  experience_title: string;
  guest_name: string;
  guest_age: number;
  guest_email: string;
  guest_phone: string;
  pax_count: number;
  seat_count: number;
  base_amount: string;
  gst_amount: string;
  total_amount: string;
  status: string;
  lock_expires_at: string;
}

export interface PaymentVerifyResponse {
  status: string;
  booking_id: number;
  booking_ref: string;
  ticket_token: string;
  booking_status: string;
  payment_status: string;
}

export interface BookingLookupResponse {
  booking_id: number;
  booking_ref: string;
  ticket_token: string;
  trip_date: string;
  experience_code: ExperienceCode;
  experience_title: string;
  vehicle_name: string;
  registration_no: string;
  guest_name: string;
  guest_age: number;
  guest_email: string;
  guest_phone: string;
  pax_count: number;
  seat_count: number;
  seat_numbers: string[];
  base_amount: string;
  gst_amount: string;
  total_amount: string;
  status: string;
  created_at: string;
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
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
      // ignore non-JSON error bodies
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function getAvailability(
  tripDate: string,
  experienceCode: ExperienceCode
): Promise<AvailabilityResponse> {
  const params = new URLSearchParams({
    trip_date: tripDate,
    experience_code: experienceCode,
  });
  return apiFetch<AvailabilityResponse>(`/api/v1/availability?${params.toString()}`);
}

export async function lockSeats(payload: {
  schedule_id: number;
  guest_email: string;
  guest_phone: string;
  guest_name: string;
  guest_age: number;
  pax_count: number;
  selected_seats: string[];
  non_refundable_accepted: boolean;
}): Promise<BookingLockResponse> {
  return apiFetch("/api/v1/bookings/lock", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function verifyPayment(payload: {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}): Promise<PaymentVerifyResponse> {
  return apiFetch("/api/v1/payments/verify", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function lookupBooking(
  bookingRef: string,
  contact: string
): Promise<BookingLookupResponse> {
  const params = new URLSearchParams({
    booking_ref: bookingRef.trim(),
    contact: contact.trim(),
  });
  return apiFetch<BookingLookupResponse>(
    `/api/v1/bookings/lookup?${params.toString()}`
  );
}

export async function downloadTicketPdf(
  bookingRef: string,
  ticketToken: string
): Promise<void> {
  const params = new URLSearchParams({ token: ticketToken });
  const res = await fetch(
    `${API_BASE_URL}/api/v1/bookings/${encodeURIComponent(bookingRef)}/ticket?${params.toString()}`
  );
  if (!res.ok) {
    throw new Error("Unable to download ticket PDF.");
  }
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${bookingRef}-ticket.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
