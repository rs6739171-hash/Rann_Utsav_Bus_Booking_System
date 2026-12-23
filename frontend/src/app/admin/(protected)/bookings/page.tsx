"use client";

import { useCallback, useEffect, useState } from "react";
import {
  type AdminBookingRow,
  cancelAndRefundBooking,
  getAdminBookings,
  getAdminVehicles,
  type VehicleRecord,
} from "@/lib/adminApi";
import { EXPERIENCES } from "@/lib/experiences";

export default function AdminBookingsPage() {
  const [bookings, setBookings] = useState<AdminBookingRow[]>([]);
  const [vehicles, setVehicles] = useState<VehicleRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [tripDate, setTripDate] = useState("");
  const [experienceCode, setExperienceCode] = useState("");
  const [vehicleId, setVehicleId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [emailFilter, setEmailFilter] = useState("");
  const [phone, setPhone] = useState("");

  // Cancel & Refund modal state
  const [modalBooking, setModalBooking] = useState<AdminBookingRow | null>(null);
  const [refundMode, setRefundMode] = useState<"RAZORPAY_ONLINE" | "CASH">(
    "RAZORPAY_ONLINE"
  );
  const [refundAmount, setRefundAmount] = useState("");
  const [reason, setReason] = useState("");
  const [cashReceiptNo, setCashReceiptNo] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadBookings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [rows, vehs] = await Promise.all([
        getAdminBookings({
          trip_date: tripDate || undefined,
          experience_code: experienceCode || undefined,
          vehicle_id: vehicleId || undefined,
          status: statusFilter || undefined,
          email: emailFilter || undefined,
          phone: phone || undefined,
        }),
        getAdminVehicles(),
      ]);
      setBookings(rows);
      setVehicles(vehs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load bookings.");
    } finally {
      setLoading(false);
    }
  }, [tripDate, experienceCode, vehicleId, statusFilter, emailFilter, phone]);

  useEffect(() => {
    loadBookings();
  }, [loadBookings]);

  function openRefundModal(row: AdminBookingRow) {
    setModalBooking(row);
    setRefundMode("RAZORPAY_ONLINE");
    setRefundAmount(row.total_amount);
    setReason("");
    setCashReceiptNo("");
  }

  async function handleRefundSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!modalBooking) return;
    setSubmitting(true);
    setError(null);
    try {
      await cancelAndRefundBooking(modalBooking.booking_id, {
        refund_mode: refundMode,
        amount: Number(refundAmount),
        reason: reason.trim(),
        cash_receipt_no:
          refundMode === "CASH" && cashReceiptNo.trim()
            ? cashReceiptNo.trim()
            : undefined,
      });
      setModalBooking(null);
      await loadBookings();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Refund failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#162033]">
          Bookings &amp; Refunds
        </h1>
        <p className="text-sm text-stone-600">
          Search reservations and process admin-authorized cancellations and
          refunds.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Filters */}
      <div className="grid gap-3 rounded-2xl border border-[#e7d8c3] bg-white p-4 shadow-sm sm:grid-cols-3 lg:grid-cols-6">
        <input
          type="date"
          value={tripDate}
          onChange={(e) => setTripDate(e.target.value)}
          className="rounded-xl border border-[#d7c4a9] px-3 py-2 text-xs outline-none"
        />
        <select
          value={experienceCode}
          onChange={(e) => setExperienceCode(e.target.value)}
          className="rounded-xl border border-[#d7c4a9] px-3 py-2 text-xs outline-none"
        >
          <option value="">All Experiences</option>
          {EXPERIENCES.map((exp) => (
            <option key={exp.code} value={exp.code}>
              {exp.title}
            </option>
          ))}
        </select>
        <select
          value={vehicleId}
          onChange={(e) => setVehicleId(e.target.value)}
          className="rounded-xl border border-[#d7c4a9] px-3 py-2 text-xs outline-none"
        >
          <option value="">All Vehicles</option>
          {vehicles.map((v) => (
            <option key={v.id} value={String(v.id)}>
              {v.name} ({v.registration_no})
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-[#d7c4a9] px-3 py-2 text-xs outline-none"
        >
          <option value="">All Statuses</option>
          <option value="CONFIRMED">CONFIRMED</option>
          <option value="PENDING_PAYMENT">PENDING_PAYMENT</option>
          <option value="CANCELLED_BY_ADMIN">CANCELLED_BY_ADMIN</option>
          <option value="EXPIRED">EXPIRED</option>
        </select>
        <input
          type="text"
          placeholder="Guest Email"
          value={emailFilter}
          onChange={(e) => setEmailFilter(e.target.value)}
          className="rounded-xl border border-[#d7c4a9] px-3 py-2 text-xs outline-none"
        />
        <input
          type="text"
          placeholder="Guest Phone"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          className="rounded-xl border border-[#d7c4a9] px-3 py-2 text-xs outline-none"
        />
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-2xl border border-[#e7d8c3] bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[#e7d8c3] bg-[#fbf8f3] text-xs font-semibold uppercase tracking-wider text-stone-600">
            <tr>
              <th className="px-4 py-3">Ref</th>
              <th className="px-4 py-3">Email &amp; Phone</th>
              <th className="px-4 py-3">Date &amp; Experience</th>
              <th className="px-4 py-3">Vehicle &amp; Pax</th>
              <th className="px-4 py-3">Total</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#f0e6d8]">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-stone-500">
                  Loading bookings...
                </td>
              </tr>
            ) : bookings.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-stone-500">
                  No bookings match the current filters.
                </td>
              </tr>
            ) : (
              bookings.map((row) => (
                <tr key={row.booking_id} className="hover:bg-[#fbf8f3]">
                  <td className="px-4 py-3 font-semibold text-[#162033]">
                    {row.booking_ref}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-[#162033]">
                      {row.guest_email}
                    </div>
                    <div className="text-xs text-stone-500">
                      +91 {row.guest_phone} &middot; {row.guest_name} (Age{" "}
                      {row.guest_age})
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{row.trip_date}</div>
                    <div className="text-xs text-stone-500">
                      {row.experience_title}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <div>{row.vehicle_name}</div>
                    <div className="text-xs text-stone-500">
                      {row.pax_count} Pax · Seats: {row.seat_numbers.join(", ")}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-semibold">
                    &#8377;{row.total_amount}
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded-full bg-[#f4ece0] px-2.5 py-0.5 text-[11px] font-semibold text-[#162033]">
                      {row.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {row.status === "CONFIRMED" && (
                      <button
                        type="button"
                        onClick={() => openRefundModal(row)}
                        className="rounded-lg bg-[#b8502c] px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-[#9c3f20]"
                      >
                        Cancel &amp; Refund
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Cancel & Refund Modal */}
      {modalBooking && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-[#162033]">
              Cancel &amp; Refund — {modalBooking.booking_ref}
            </h2>
            <p className="mt-1 text-xs text-stone-500">
              Guest: {modalBooking.guest_name} &middot; Total Paid: &#8377;
              {modalBooking.total_amount}
            </p>

            <form onSubmit={handleRefundSubmit} className="mt-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                  Refund Mode
                </label>
                <select
                  value={refundMode}
                  onChange={(e) =>
                    setRefundMode(e.target.value as "RAZORPAY_ONLINE" | "CASH")
                  }
                  className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none"
                >
                  <option value="RAZORPAY_ONLINE">Razorpay Online Refund</option>
                  <option value="CASH">Cash Refund at Desk</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                  Refund Amount (INR)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="1"
                  max={modalBooking.total_amount}
                  required
                  value={refundAmount}
                  onChange={(e) => setRefundAmount(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none"
                />
              </div>

              {refundMode === "CASH" && (
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                    Cash Receipt No. (Optional)
                  </label>
                  <input
                    type="text"
                    value={cashReceiptNo}
                    onChange={(e) => setCashReceiptNo(e.target.value)}
                    placeholder="e.g. DESK-2026-042"
                    className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                  Reason *
                </label>
                <textarea
                  required
                  minLength={3}
                  rows={3}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Reason for admin cancellation and refund..."
                  className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2 text-sm outline-none"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalBooking(null)}
                  className="rounded-xl border border-[#d7c4a9] px-4 py-2 text-sm font-semibold text-stone-700"
                >
                  Close
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-xl bg-[#b8502c] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9c3f20] disabled:opacity-60"
                >
                  {submitting ? "Processing..." : "Confirm Cancel & Refund"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
