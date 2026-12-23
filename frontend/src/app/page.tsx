"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  BOOKING_END_DATE,
  EXPERIENCES,
  type ExperienceCode,
  getTodayISO,
} from "@/lib/experiences";

export default function HomePage() {
  const router = useRouter();
  const today = getTodayISO();
  const [selectedDate, setSelectedDate] = useState<string>(today);

  function handleExplore(code: ExperienceCode) {
    const params = new URLSearchParams({
      date: selectedDate,
      experience: code,
    });
    router.push(`/book?${params.toString()}`);
  }

  return (
    <main>
      {/* Hero */}
      <section className="relative overflow-hidden bg-[#162033] text-[#fbf8f3]">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,_rgba(184,80,44,0.32),_transparent_55%)]" />
        <div className="relative mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-22">
          <p className="text-xs font-semibold uppercase tracking-[0.28em] text-[#e7b875]">
            Lallooji &amp; Sons &middot; Rann Utsav, Dhordo
          </p>
          <h1 className="mt-4 max-w-3xl text-4xl font-bold tracking-tight sm:text-5xl">
            Vista Dome Tourism Experiences Across the White Rann
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-stone-300">
            Travel in panoramic glass-roof luxury across the Road to Heaven and
            the Harappan heritage of Dholavira. Reserve your exact seats online
            for departures through February 28, 2027.
          </p>

          {/* Date Selector Bar */}
          <div className="mt-8 inline-flex flex-col gap-3 rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur sm:flex-row sm:items-center">
            <label
              htmlFor="travel-date"
              className="text-xs font-semibold uppercase tracking-wider text-[#e7b875]"
            >
              Select Departure Date
            </label>
            <input
              id="travel-date"
              type="date"
              value={selectedDate}
              min={today}
              max={BOOKING_END_DATE}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="rounded-lg border border-white/20 bg-[#0d1523] px-3.5 py-2 text-sm font-medium text-white outline-none focus:border-[#c89b3c]"
            />
            <span className="text-xs text-stone-300">
              Season valid till 28 Feb 2027
            </span>
          </div>
        </div>
      </section>

      {/* Experience Cards */}
      <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <div className="mb-8 flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#b8502c]">
              Curated Departures
            </p>
            <h2 className="mt-1 text-2xl font-bold text-[#162033] sm:text-3xl">
              Choose Your Vista Dome Experience
            </h2>
          </div>
          <p className="text-sm text-stone-600">
            All fares are per seat, excluding 5% GST. Non-refundable once confirmed.
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          {EXPERIENCES.map((exp) => {
            const gst = Math.round(exp.basePrice * (exp.gstPercent / 100));
            const total = exp.basePrice + gst;
            return (
              <article
                key={exp.code}
                className="flex flex-col justify-between rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="rounded-full bg-[#f4ece0] px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#b8502c]">
                      {exp.highlight}
                    </span>
                    <span className="text-xs font-medium text-stone-500">
                      Departs {exp.departureTime}
                    </span>
                  </div>

                  <h3 className="mt-4 text-xl font-bold text-[#162033]">
                    {exp.title}
                  </h3>
                  <p className="mt-1 text-sm text-stone-600">{exp.subtitle}</p>

                  <div className="mt-5 rounded-xl bg-[#fbf8f3] p-3.5">
                    <div className="flex items-baseline gap-2">
                      <span className="text-2xl font-bold text-[#162033]">
                        &#8377;{exp.basePrice.toLocaleString("en-IN")}
                      </span>
                      <span className="text-xs font-medium text-stone-600">
                        + {exp.gstPercent}% GST (&#8377;{total.toLocaleString("en-IN")} total)
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-stone-500">
                      Reporting: {exp.reportingTime} &middot; Departure: {exp.departureTime}
                    </p>
                  </div>

                  <ul className="mt-5 space-y-2 text-sm text-stone-700">
                    {exp.inclusions.map((inc) => (
                      <li key={inc} className="flex items-start gap-2">
                        <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#b8502c]" />
                        <span>{inc}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <button
                  type="button"
                  onClick={() => handleExplore(exp.code)}
                  className="mt-6 w-full rounded-xl bg-[#b8502c] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#9c3f20]"
                >
                  Select Seats for {selectedDate}
                </button>
              </article>
            );
          })}
        </div>
      </section>
    </main>
  );
}
