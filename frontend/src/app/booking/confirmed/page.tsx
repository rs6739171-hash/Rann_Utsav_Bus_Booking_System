"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { downloadTicketPdf } from "@/lib/api";

function ConfirmedContent() {
  const searchParams = useSearchParams();
  const bookingRef = searchParams.get("booking_ref") || "";
  const ticketToken = searchParams.get("token") || "";
  const [error, setError] = useState<string | null>(null);

  async function handleDownload() {
    setError(null);
    try {
      await downloadTicketPdf(bookingRef, ticketToken);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to download ticket PDF."
      );
    }
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-14 sm:px-6">
      <div className="rounded-2xl border border-emerald-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-xl font-bold text-emerald-700">
          &#10003;
        </div>
        <p className="mt-4 text-xs font-semibold uppercase tracking-[0.22em] text-emerald-700">
          Booking Confirmed
        </p>
        <h1 className="mt-2 text-2xl font-bold text-[#162033]">
          Reference: {bookingRef || "Confirmed"}
        </h1>
        <p className="mt-2 text-sm text-stone-600">
          Your Vista Dome seats are confirmed. Download your PDF boarding pass
          below, or retrieve it anytime from Find My Ticket using your Booking
          Reference and Email/Phone.
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
          {bookingRef && ticketToken && (
            <button
              type="button"
              onClick={handleDownload}
              className="rounded-xl bg-[#b8502c] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#9c3f20]"
            >
              Download Ticket PDF
            </button>
          )}
          <Link
            href="/find-ticket"
            className="rounded-xl border border-[#d7c4a9] px-5 py-3 text-sm font-semibold text-[#162033] transition hover:bg-[#fbf8f3]"
          >
            Find My Ticket
          </Link>
        </div>
      </div>
    </main>
  );
}

export default function BookingConfirmedPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-2xl px-4 py-14 text-center text-sm text-stone-500">
          Loading confirmation...
        </div>
      }
    >
      <ConfirmedContent />
    </Suspense>
  );
}
