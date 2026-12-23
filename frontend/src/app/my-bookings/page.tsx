"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  downloadTicketPdf,
  getGuestToken,
  getMyBookings,
  type GuestBookingItem,
} from "@/lib/api";

export default function MyBookingsPage() {
  const router = useRouter();
  const [bookings, setBookings] = useState<GuestBookingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getGuestToken()) {
      router.push("/login?redirect=/my-bookings");
      return;
    }
    getMyBookings()
      .then(setBookings)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load bookings.")
      )
      .finally(() => setLoading(false));
  }, [router]);

  return (
    <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
      <div className="mb-8 flex items-center justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#b8502c]">
            Guest Portal
          </p>
          <h1 className="mt-1 text-2xl font-bold text-[#162033] sm:text-3xl">
            My Bookings
          </h1>
        </div>
        <Link
          href="/book"
          className="rounded-xl bg-[#162033] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-[#b8502c]"
        >
          Book New Experience
        </Link>
      </div>

      {error && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-[#e7d8c3] bg-white p-12 text-center text-sm text-stone-500">
          Loading your bookings...
        </div>
      ) : bookings.length === 0 ? (
        <div className="rounded-2xl border border-[#e7d8c3] bg-white p-10 text-center">
          <p className="text-sm text-stone-600">
            You have no Vista Dome bookings yet.
          </p>
          <Link
            href="/book"
            className="mt-4 inline-block rounded-xl bg-[#b8502c] px-5 py-2.5 text-sm font-semibold text-white"
          >
            Explore Departures
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {bookings.map((b) => (
            <article
              key={b.booking_id}
              className="flex flex-col justify-between gap-4 rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm sm:flex-row sm:items-center"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="text-sm font-bold text-[#162033]">
                    {b.booking_ref}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      b.status === "CONFIRMED"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {b.status}
                  </span>
                </div>
                <h2 className="text-lg font-bold text-[#162033]">
                  {b.experience_title}
                </h2>
                <p className="text-sm text-stone-600">
                  Date: <span className="font-medium">{b.trip_date}</span> &middot;{" "}
                  {b.vehicle_name} ({b.registration_no})
                </p>
                <p className="text-sm text-stone-600">
                  Seats:{" "}
                  <span className="font-semibold text-[#162033]">
                    {b.seat_numbers.join(", ")}
                  </span>{" "}
                  &middot; Total Paid: &#8377;{b.total_amount}
                </p>
              </div>

              {b.status === "CONFIRMED" && (
                <button
                  type="button"
                  onClick={() => downloadTicketPdf(b.booking_ref)}
                  className="shrink-0 rounded-xl bg-[#b8502c] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#9c3f20]"
                >
                  Download Ticket PDF
                </button>
              )}
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
