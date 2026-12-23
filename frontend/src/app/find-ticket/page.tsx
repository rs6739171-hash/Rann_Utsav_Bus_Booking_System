"use client";

import { useState } from "react";
import {
  type BookingLookupResponse,
  downloadTicketPdf,
  lookupBooking,
} from "@/lib/api";

export default function FindTicketPage() {
  const [bookingRef, setBookingRef] = useState("");
  const [contact, setContact] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [booking, setBooking] = useState<BookingLookupResponse | null>(null);

  async function handleLookup(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBooking(null);
    setLoading(true);
    try {
      const res = await lookupBooking(bookingRef, contact);
      setBooking(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not find matching booking."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm sm:p-8">
        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#b8502c]">
          Guest Self-Service
        </p>
        <h1 className="mt-2 text-2xl font-bold text-[#162033]">
          Find My Ticket
        </h1>
        <p className="mt-1 text-sm text-stone-600">
          Enter your Booking Reference and the Email ID or Phone Number used at
          checkout to view your reservation and download your PDF boarding pass.
        </p>

        <form onSubmit={handleLookup} className="mt-6 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
              Booking Reference *
            </label>
            <input
              type="text"
              required
              value={bookingRef}
              onChange={(e) => setBookingRef(e.target.value)}
              placeholder="e.g. LJS-20261225-ABCD"
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none focus:border-[#b8502c]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
              Email ID or Phone Number *
            </label>
            <input
              type="text"
              required
              value={contact}
              onChange={(e) => setContact(e.target.value)}
              placeholder="you@example.com or 9876543210"
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none focus:border-[#b8502c]"
            />
          </div>

          <div className="sm:col-span-2">
            <button
              type="submit"
              disabled={loading}
              className="rounded-xl bg-[#162033] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#b8502c] disabled:opacity-60"
            >
              {loading ? "Searching..." : "Retrieve Booking"}
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {booking && (
          <div className="mt-8 rounded-2xl border border-[#e7d8c3] bg-[#fbf8f3] p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-base font-bold text-[#162033]">
                {booking.booking_ref}
              </span>
              <span
                className={`rounded-full px-3 py-0.5 text-xs font-semibold ${
                  booking.status === "CONFIRMED"
                    ? "bg-emerald-100 text-emerald-800"
                    : "bg-amber-100 text-amber-800"
                }`}
              >
                {booking.status}
              </span>
            </div>

            <h2 className="mt-2 text-xl font-bold text-[#162033]">
              {booking.experience_title}
            </h2>
            <div className="mt-3 grid gap-2 text-sm text-stone-700 sm:grid-cols-2">
              <p>
                <span className="font-semibold">Date:</span> {booking.trip_date}
              </p>
              <p>
                <span className="font-semibold">Vehicle:</span>{" "}
                {booking.vehicle_name} ({booking.registration_no})
              </p>
              <p>
                <span className="font-semibold">Pax:</span> {booking.pax_count}{" "}
                (Seats: {booking.seat_numbers.join(", ")})
              </p>
              <p>
                <span className="font-semibold">Total Paid:</span> &#8377;
                {booking.total_amount}
              </p>
              <p>
                <span className="font-semibold">Guest:</span>{" "}
                {booking.guest_name} (Age {booking.guest_age})
              </p>
              <p>
                <span className="font-semibold">Email:</span>{" "}
                {booking.guest_email}
              </p>
              <p>
                <span className="font-semibold">Phone:</span> +91{" "}
                {booking.guest_phone}
              </p>
            </div>

            {booking.status === "CONFIRMED" && (
              <button
                type="button"
                onClick={() =>
                  downloadTicketPdf(booking.booking_ref, booking.ticket_token)
                }
                className="mt-5 rounded-xl bg-[#b8502c] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#9c3f20]"
              >
                Download Ticket PDF
              </button>
            )}
          </div>
        )}
      </div>
    </main>
  );
}
