"use client";

import Script from "next/script";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { SeatMap } from "@/components/SeatMap";
import {
  type AvailabilityResponse,
  downloadTicketPdf,
  getAvailability,
  getGuestToken,
  lockSeats,
  type PaymentVerifyResponse,
  verifyPayment,
} from "@/lib/api";
import {
  BOOKING_END_DATE,
  EXPERIENCES,
  type ExperienceCode,
  getTodayISO,
} from "@/lib/experiences";

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => {
      open: () => void;
    };
  }
}

function BookingFlow() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const today = getTodayISO();
  const initialDate = searchParams.get("date") || today;
  const initialExp =
    (searchParams.get("experience") as ExperienceCode | null) || "DHOLAVIRA_AM";

  const [tripDate, setTripDate] = useState(initialDate);
  const [experienceCode, setExperienceCode] =
    useState<ExperienceCode>(initialExp);
  const [availability, setAvailability] = useState<AvailabilityResponse | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedScheduleId, setSelectedScheduleId] = useState<number | null>(
    null
  );
  const [selectedSeats, setSelectedSeats] = useState<string[]>([]);
  const [passengerNames, setPassengerNames] = useState<Record<string, string>>(
    {}
  );
  const [nonRefundableAccepted, setNonRefundableAccepted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [confirmed, setConfirmed] = useState<PaymentVerifyResponse | null>(
    null
  );

  const loadAvailability = useCallback(async () => {
    setLoading(true);
    setError(null);
    setSelectedSeats([]);
    setSelectedScheduleId(null);
    try {
      const data = await getAvailability(tripDate, experienceCode);
      setAvailability(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load availability."
      );
      setAvailability(null);
    } finally {
      setLoading(false);
    }
  }, [tripDate, experienceCode]);

  useEffect(() => {
    loadAvailability();
  }, [loadAvailability]);

  function handleToggleSeat(scheduleId: number, seatNumber: string) {
    if (selectedScheduleId !== null && selectedScheduleId !== scheduleId) {
      setSelectedScheduleId(scheduleId);
      setSelectedSeats([seatNumber]);
      return;
    }
    setSelectedScheduleId(scheduleId);
    setSelectedSeats((prev) =>
      prev.includes(seatNumber)
        ? prev.filter((s) => s !== seatNumber)
        : [...prev, seatNumber]
    );
  }

  async function handleProceedToPay() {
    setError(null);
    if (!getGuestToken()) {
      const redirect = `/book?date=${tripDate}&experience=${experienceCode}`;
      router.push(`/login?redirect=${encodeURIComponent(redirect)}`);
      return;
    }
    if (!selectedScheduleId || selectedSeats.length === 0) {
      setError("Please select at least one seat.");
      return;
    }
    if (!nonRefundableAccepted) {
      setError(
        "Please accept the non-refundable and non-cancellable policy to proceed."
      );
      return;
    }

    const names = selectedSeats.map((s) => (passengerNames[s] || "").trim());
    if (names.some((n) => !n)) {
      setError("Please enter a passenger name for each selected seat.");
      return;
    }

    setSubmitting(true);
    try {
      const lock = await lockSeats({
        schedule_id: selectedScheduleId,
        seat_numbers: selectedSeats,
        passenger_names: names,
        non_refundable_accepted: true,
      });

      if (!window.Razorpay) {
        throw new Error(
          "Razorpay Checkout failed to load. Please refresh and try again."
        );
      }

      const rzp = new window.Razorpay({
        key: lock.razorpay_key_id,
        amount: lock.amount_paise,
        currency: "INR",
        name: "Lallooji & Sons — Vista Dome",
        description: `${lock.experience_title} (${lock.booking_ref})`,
        order_id: lock.razorpay_order_id,
        handler: async (response: {
          razorpay_order_id: string;
          razorpay_payment_id: string;
          razorpay_signature: string;
        }) => {
          try {
            const verified = await verifyPayment(response);
            setConfirmed(verified);
          } catch (verifyErr) {
            setError(
              verifyErr instanceof Error
                ? verifyErr.message
                : "Payment verification failed."
            );
          } finally {
            setSubmitting(false);
          }
        },
        modal: {
          ondismiss: () => {
            setSubmitting(false);
          },
        },
        theme: { color: "#b8502c" },
      });
      rzp.open();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to lock seats.");
      setSubmitting(false);
    }
  }

  if (confirmed) {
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
            Reference: {confirmed.booking_ref}
          </h1>
          <p className="mt-2 text-sm text-stone-600">
            Your Vista Dome seats are confirmed. Please carry your PDF boarding
            pass to the reporting point.
          </p>
          <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
            <button
              type="button"
              onClick={() => downloadTicketPdf(confirmed.booking_ref)}
              className="rounded-xl bg-[#b8502c] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#9c3f20]"
            >
              Download Ticket PDF
            </button>
            <button
              type="button"
              onClick={() => router.push("/my-bookings")}
              className="rounded-xl border border-[#d7c4a9] px-5 py-3 text-sm font-semibold text-[#162033] transition hover:bg-[#fbf8f3]"
            >
              View My Bookings
            </button>
          </div>
        </div>
      </main>
    );
  }

  const basePerSeat = availability
    ? Number(availability.pricing.base_price)
    : 0;
  const gstPerSeat = availability ? Number(availability.pricing.gst_amount) : 0;
  const totalPerSeat = availability
    ? Number(availability.pricing.total_per_seat)
    : 0;
  const seatCount = selectedSeats.length;

  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <Script src="https://checkout.razorpay.com/v1/checkout.js" />

      {/* Controls */}
      <div className="mb-8 flex flex-col gap-4 rounded-2xl border border-[#e7d8c3] bg-white p-5 shadow-sm sm:flex-row sm:items-end sm:justify-between">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-500">
              Experience
            </label>
            <select
              value={experienceCode}
              onChange={(e) =>
                setExperienceCode(e.target.value as ExperienceCode)
              }
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] bg-[#fbf8f3] px-3.5 py-2.5 text-sm font-medium text-[#162033] outline-none focus:border-[#b8502c]"
            >
              {EXPERIENCES.map((exp) => (
                <option key={exp.code} value={exp.code}>
                  {exp.title} (&#8377;{exp.basePrice} + 5% GST)
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-500">
              Trip Date
            </label>
            <input
              type="date"
              value={tripDate}
              min={today}
              max={BOOKING_END_DATE}
              onChange={(e) => setTripDate(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] bg-[#fbf8f3] px-3.5 py-2.5 text-sm font-medium text-[#162033] outline-none focus:border-[#b8502c]"
            />
          </div>
        </div>

        {availability && (
          <div className="text-sm font-medium text-stone-600">
            Remaining Seats:{" "}
            <span className="font-bold text-[#162033]">
              {availability.total_remaining_seats}
            </span>
          </div>
        )}
      </div>

      {error && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-[#e7d8c3] bg-white p-12 text-center text-sm text-stone-500">
          Checking live seat availability...
        </div>
      ) : availability?.status === "SOLD_OUT" ? (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-6 text-amber-950">
          <h2 className="text-lg font-bold">Sold Out for {tripDate}</h2>
          <p className="mt-1 text-sm">
            No seats available for the given date. You can book for another date
            valid till 28th Feb.
          </p>
          {availability.next_available_dates.length > 0 && (
            <div className="mt-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-amber-800">
                Next Available Dates:
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {availability.next_available_dates.map((nextDate) => (
                  <button
                    key={nextDate}
                    type="button"
                    onClick={() => setTripDate(nextDate)}
                    className="rounded-full border border-amber-400 bg-white px-3.5 py-1.5 text-xs font-semibold text-amber-900 transition hover:bg-amber-100"
                  >
                    {nextDate}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="grid gap-8 lg:grid-cols-3">
          {/* Seat Maps */}
          <div className="space-y-6 lg:col-span-2">
            <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-stone-600">
              <span className="flex items-center gap-1.5">
                <span className="h-3.5 w-3.5 rounded border border-[#d7c4a9] bg-white" />
                Available
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-3.5 w-3.5 rounded bg-[#b8502c]" />
                Selected
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-3.5 w-3.5 rounded border border-amber-300 bg-amber-100" />
                Locked
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-3.5 w-3.5 rounded border border-stone-300 bg-stone-200" />
                Booked
              </span>
            </div>

            {availability?.schedules.map((sched) => (
              <section
                key={sched.schedule_id}
                className="rounded-2xl border border-[#e7d8c3] bg-white p-5 shadow-sm"
              >
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-lg font-bold text-[#162033]">
                      {sched.vehicle_name}
                    </h3>
                    <p className="text-xs text-stone-500">
                      {sched.custom_type_label || sched.vehicle_type} &middot;{" "}
                      {sched.registration_no}
                    </p>
                  </div>
                  <span className="rounded-full bg-[#f4ece0] px-3 py-1 text-xs font-semibold text-[#162033]">
                    {sched.remaining_seats} / {sched.total_seats} seats open
                  </span>
                </div>

                <SeatMap
                  schedule={sched}
                  selectedSeats={
                    selectedScheduleId === sched.schedule_id
                      ? selectedSeats
                      : []
                  }
                  onToggleSeat={(seatNo) =>
                    handleToggleSeat(sched.schedule_id, seatNo)
                  }
                />
              </section>
            ))}
          </div>

          {/* Checkout Summary */}
          <aside className="h-fit rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm">
            <h2 className="text-lg font-bold text-[#162033]">
              Booking Summary
            </h2>
            <p className="mt-1 text-xs text-stone-500">
              {availability?.experience_title} &middot; {tripDate}
            </p>

            {seatCount === 0 ? (
              <p className="mt-6 rounded-xl bg-[#fbf8f3] p-4 text-sm text-stone-600">
                Select one or more available seats from the vehicle map to
                continue.
              </p>
            ) : (
              <div className="mt-5 space-y-4">
                <div className="space-y-2.5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                    Passenger Details
                  </p>
                  {selectedSeats.map((seatNo) => (
                    <div key={seatNo} className="flex items-center gap-2">
                      <span className="flex h-8 w-10 shrink-0 items-center justify-center rounded-lg bg-[#f4ece0] text-xs font-bold text-[#162033]">
                        {seatNo}
                      </span>
                      <input
                        type="text"
                        placeholder={`Passenger name for seat ${seatNo}`}
                        value={passengerNames[seatNo] || ""}
                        onChange={(e) =>
                          setPassengerNames((prev) => ({
                            ...prev,
                            [seatNo]: e.target.value,
                          }))
                        }
                        className="w-full rounded-lg border border-[#d7c4a9] px-3 py-1.5 text-sm outline-none focus:border-[#b8502c]"
                      />
                    </div>
                  ))}
                </div>

                <div className="space-y-1.5 border-t border-[#e7d8c3] pt-4 text-sm">
                  <div className="flex justify-between text-stone-600">
                    <span>
                      Base Fare ({seatCount} &times; &#8377;{basePerSeat})
                    </span>
                    <span>&#8377;{(basePerSeat * seatCount).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-stone-600">
                    <span>GST (5%)</span>
                    <span>&#8377;{(gstPerSeat * seatCount).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between border-t border-dashed border-[#e7d8c3] pt-2 text-base font-bold text-[#162033]">
                    <span>Total Payable</span>
                    <span>&#8377;{(totalPerSeat * seatCount).toFixed(2)}</span>
                  </div>
                </div>

                <label className="flex items-start gap-2.5 rounded-xl bg-[#fbf8f3] p-3 text-xs text-stone-700">
                  <input
                    type="checkbox"
                    checked={nonRefundableAccepted}
                    onChange={(e) => setNonRefundableAccepted(e.target.checked)}
                    className="mt-0.5 h-4 w-4 accent-[#b8502c]"
                  />
                  <span>
                    I understand this booking cannot be cancelled or refunded
                    once confirmed.
                  </span>
                </label>

                <button
                  type="button"
                  disabled={submitting}
                  onClick={handleProceedToPay}
                  className="w-full rounded-xl bg-[#b8502c] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#9c3f20] disabled:opacity-60"
                >
                  {submitting
                    ? "Locking Seats & Opening Checkout..."
                    : "Lock Seats & Pay with Razorpay"}
                </button>
              </div>
            )}
          </aside>
        </div>
      )}
    </main>
  );
}

export default function BookPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl px-4 py-12 text-center text-sm text-stone-500">
          Loading booking portal...
        </div>
      }
    >
      <BookingFlow />
    </Suspense>
  );
}
