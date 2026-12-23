"use client";

import Script from "next/script";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { SeatMap } from "@/components/SeatMap";
import {
  type AvailabilityResponse,
  getAvailability,
  lockSeats,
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

  const [paxCount, setPaxCount] = useState<number>(1);
  const [selectedScheduleId, setSelectedScheduleId] = useState<number | null>(
    null
  );
  const [selectedSeats, setSelectedSeats] = useState<string[]>([]);
  const [guestEmail, setGuestEmail] = useState("");
  const [guestPhone, setGuestPhone] = useState("");
  const [guestName, setGuestName] = useState("");
  const [guestAge, setGuestAge] = useState("");
  const [nonRefundableAccepted, setNonRefundableAccepted] = useState(false);
  const [submitting, setSubmitting] = useState(false);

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

  function handlePaxChange(nextPax: number) {
    setPaxCount(nextPax);
    setSelectedSeats((prev) => prev.slice(0, nextPax));
  }

  function handleToggleSeat(scheduleId: number, seatNumber: string) {
    setError(null);
    if (selectedScheduleId !== null && selectedScheduleId !== scheduleId) {
      setSelectedScheduleId(scheduleId);
      setSelectedSeats([seatNumber]);
      return;
    }
    setSelectedScheduleId(scheduleId);
    setSelectedSeats((prev) => {
      if (prev.includes(seatNumber)) {
        return prev.filter((s) => s !== seatNumber);
      }
      if (prev.length >= paxCount) {
        setError(
          `You selected ${paxCount} pax. Deselect a seat or increase Number of Pax.`
        );
        return prev;
      }
      return [...prev, seatNumber];
    });
  }

  async function handleProceedToPay() {
    setError(null);
    if (!selectedScheduleId || selectedSeats.length !== paxCount) {
      setError(`Please select exactly ${paxCount} seat(s) to match Number of Pax.`);
      return;
    }
    if (!guestName.trim()) {
      setError("Please enter your Full Name.");
      return;
    }
    const parsedAge = Number(guestAge);
    if (!Number.isInteger(parsedAge) || parsedAge < 1 || parsedAge > 120) {
      setError("Please enter a valid Age (1 to 120).");
      return;
    }
    if (!guestEmail.trim() || !guestEmail.includes("@")) {
      setError("Please enter a valid Email ID.");
      return;
    }
    if (!/^[6-9]\d{9}$/.test(guestPhone.trim())) {
      setError("Please enter a valid 10-digit Indian phone number.");
      return;
    }
    if (!nonRefundableAccepted) {
      setError(
        "Please accept the non-refundable and non-cancellable policy to proceed."
      );
      return;
    }

    setSubmitting(true);
    try {
      const lock = await lockSeats({
        schedule_id: selectedScheduleId,
        guest_email: guestEmail.trim(),
        guest_phone: guestPhone.trim(),
        guest_name: guestName.trim(),
        guest_age: parsedAge,
        pax_count: paxCount,
        selected_seats: selectedSeats,
        non_refundable_accepted: true,
      });

      if (lock.razorpay_order_id.startsWith("order_demo_")) {
        const verified = await verifyPayment({
          razorpay_order_id: lock.razorpay_order_id,
          razorpay_payment_id: `pay_demo_${Date.now()}`,
          razorpay_signature: "demo_signature",
        });
        const params = new URLSearchParams({
          booking_ref: verified.booking_ref,
          token: verified.ticket_token,
        });
        router.push(`/booking/confirmed?${params.toString()}`);
        return;
      }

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
        prefill: {
          name: guestName.trim() || undefined,
          email: guestEmail.trim(),
          contact: guestPhone.trim(),
        },
        handler: async (response: {
          razorpay_order_id: string;
          razorpay_payment_id: string;
          razorpay_signature: string;
        }) => {
          try {
            const verified = await verifyPayment(response);
            const params = new URLSearchParams({
              booking_ref: verified.booking_ref,
              token: verified.ticket_token,
            });
            router.push(`/booking/confirmed?${params.toString()}`);
          } catch (verifyErr) {
            setError(
              verifyErr instanceof Error
                ? verifyErr.message
                : "Payment verification failed."
            );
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

  const basePerSeat = availability
    ? Number(availability.pricing.base_price)
    : 0;
  const gstPerSeat = availability ? Number(availability.pricing.gst_amount) : 0;
  const totalPerSeat = availability
    ? Number(availability.pricing.total_per_seat)
    : 0;

  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <Script src="https://checkout.razorpay.com/v1/checkout.js" />

      {/* Controls */}
      <div className="mb-8 flex flex-col gap-4 rounded-2xl border border-[#e7d8c3] bg-white p-5 shadow-sm lg:flex-row lg:items-end lg:justify-between">
        <div className="grid gap-4 sm:grid-cols-3">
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

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-500">
              Number of Pax
            </label>
            <select
              value={paxCount}
              onChange={(e) => handlePaxChange(Number(e.target.value))}
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] bg-[#fbf8f3] px-3.5 py-2.5 text-sm font-medium text-[#162033] outline-none focus:border-[#b8502c]"
            >
              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => (
                <option key={n} value={n}>
                  {n} {n === 1 ? "Passenger" : "Passengers"}
                </option>
              ))}
            </select>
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
            <div className="flex flex-wrap items-center justify-between gap-4 text-xs font-medium text-stone-600">
              <div className="flex flex-wrap items-center gap-4">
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
              <span className="font-semibold text-[#162033]">
                Selected {selectedSeats.length} / {paxCount} seats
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

          {/* Direct Guest Checkout Summary */}
          <aside className="h-fit rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm">
            <h2 className="text-lg font-bold text-[#162033]">
              Direct Checkout
            </h2>
            <p className="mt-1 text-xs text-stone-500">
              {availability?.experience_title} &middot; {tripDate}
            </p>

            <div className="mt-5 space-y-4">
              <div className="space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                  Contact Details (No Login Required)
                </p>

                <div>
                  <label className="block text-xs font-medium text-stone-600">
                    Email ID *
                  </label>
                  <input
                    type="email"
                    required
                    value={guestEmail}
                    onChange={(e) => setGuestEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="mt-1 w-full rounded-lg border border-[#d7c4a9] px-3 py-2 text-sm outline-none focus:border-[#b8502c]"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-stone-600">
                    10-Digit Phone Number *
                  </label>
                  <div className="mt-1 flex items-center rounded-lg border border-[#d7c4a9] focus-within:border-[#b8502c]">
                    <span className="border-r border-[#e7d8c3] bg-[#fbf8f3] px-2.5 py-2 text-xs font-medium text-stone-600">
                      +91
                    </span>
                    <input
                      type="tel"
                      required
                      maxLength={10}
                      value={guestPhone}
                      onChange={(e) =>
                        setGuestPhone(e.target.value.replace(/\D/g, ""))
                      }
                      placeholder="9876543210"
                      className="w-full rounded-r-lg px-3 py-2 text-sm outline-none"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2.5">
                  <div className="col-span-2">
                    <label className="block text-xs font-medium text-stone-600">
                      Full Name *
                    </label>
                    <input
                      type="text"
                      required
                      value={guestName}
                      onChange={(e) => setGuestName(e.target.value)}
                      placeholder="e.g. Aarav Patel"
                      className="mt-1 w-full rounded-lg border border-[#d7c4a9] px-3 py-2 text-sm outline-none focus:border-[#b8502c]"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-stone-600">
                      Age *
                    </label>
                    <input
                      type="number"
                      required
                      min={1}
                      max={120}
                      value={guestAge}
                      onChange={(e) => setGuestAge(e.target.value)}
                      placeholder="28"
                      className="mt-1 w-full rounded-lg border border-[#d7c4a9] px-3 py-2 text-sm outline-none focus:border-[#b8502c]"
                    />
                  </div>
                </div>
              </div>

              <div className="space-y-1.5 border-t border-[#e7d8c3] pt-4 text-sm">
                <div className="flex justify-between text-stone-600">
                  <span>
                    Selected Seats ({selectedSeats.length} / {paxCount})
                  </span>
                  <span className="font-medium text-[#162033]">
                    {selectedSeats.length > 0 ? selectedSeats.join(", ") : "—"}
                  </span>
                </div>
                <div className="flex justify-between text-stone-600">
                  <span>
                    Base Fare ({paxCount} &times; &#8377;{basePerSeat})
                  </span>
                  <span>&#8377;{(basePerSeat * paxCount).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-stone-600">
                  <span>GST (5%)</span>
                  <span>&#8377;{(gstPerSeat * paxCount).toFixed(2)}</span>
                </div>
                <div className="flex justify-between border-t border-dashed border-[#e7d8c3] pt-2 text-base font-bold text-[#162033]">
                  <span>Total Payable</span>
                  <span>&#8377;{(totalPerSeat * paxCount).toFixed(2)}</span>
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
                  I understand this booking cannot be cancelled or refunded once
                  confirmed.
                </span>
              </label>

              <button
                type="button"
                disabled={submitting || selectedSeats.length !== paxCount}
                onClick={handleProceedToPay}
                className="w-full rounded-xl bg-[#b8502c] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#9c3f20] disabled:opacity-60"
              >
                {submitting
                  ? "Locking Seats & Opening Checkout..."
                  : "Lock Seats & Pay with Razorpay"}
              </button>
            </div>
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
