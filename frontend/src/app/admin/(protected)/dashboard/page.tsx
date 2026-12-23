"use client";

import { useCallback, useEffect, useState } from "react";
import {
  type AdminDashboardResponse,
  getAdminDashboard,
} from "@/lib/adminApi";
import { BOOKING_END_DATE, EXPERIENCES, getTodayISO } from "@/lib/experiences";

export default function AdminDashboardPage() {
  const today = getTodayISO();
  const [tripDate, setTripDate] = useState(today);
  const [experienceCode, setExperienceCode] = useState("");
  const [data, setData] = useState<AdminDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getAdminDashboard({
        trip_date: tripDate,
        experience_code: experienceCode || undefined,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, [tripDate, experienceCode]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#162033]">
          Operations Dashboard
        </h1>
        <p className="text-sm text-stone-600">
          Real-time Vista Dome seat occupancy, revenue, and refund summary.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-[#e7d8c3] bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
            Today&apos;s Confirmed Seats
          </p>
          <p className="mt-2 text-3xl font-bold text-[#162033]">
            {data?.todays_confirmed_seats ?? "—"}
          </p>
        </div>

        <div className="rounded-2xl border border-[#e7d8c3] bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
            Total Revenue
          </p>
          <p className="mt-2 text-3xl font-bold text-[#162033]">
            &#8377;{data ? Number(data.total_revenue).toLocaleString("en-IN") : "—"}
          </p>
        </div>

        <div className="rounded-2xl border border-[#e7d8c3] bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
            Pending Locks
          </p>
          <p className="mt-2 text-3xl font-bold text-[#b8502c]">
            {data?.pending_locks ?? "—"}
          </p>
        </div>

        <div className="rounded-2xl border border-[#e7d8c3] bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
            Online vs. Cash Refunds
          </p>
          <p className="mt-2 text-lg font-bold text-[#162033]">
            &#8377;{data ? Number(data.online_refunds_total).toLocaleString("en-IN") : "0"}{" "}
            <span className="text-xs font-normal text-stone-500">Online</span>
          </p>
          <p className="text-sm font-semibold text-stone-700">
            &#8377;{data ? Number(data.cash_refunds_total).toLocaleString("en-IN") : "0"}{" "}
            <span className="text-xs font-normal text-stone-500">Cash</span>
          </p>
        </div>
      </div>

      {/* Quick Filter + Occupancy Bars */}
      <section className="rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-[#162033]">
              Live Vehicle Occupancy
            </h2>
            <p className="text-xs text-stone-500">
              Filter by departure date and experience.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <input
              type="date"
              value={tripDate}
              max={BOOKING_END_DATE}
              onChange={(e) => setTripDate(e.target.value)}
              className="rounded-xl border border-[#d7c4a9] bg-[#fbf8f3] px-3 py-2 text-sm outline-none"
            />
            <select
              value={experienceCode}
              onChange={(e) => setExperienceCode(e.target.value)}
              className="rounded-xl border border-[#d7c4a9] bg-[#fbf8f3] px-3 py-2 text-sm outline-none"
            >
              <option value="">All Experiences</option>
              {EXPERIENCES.map((exp) => (
                <option key={exp.code} value={exp.code}>
                  {exp.title}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <p className="text-sm text-stone-500">Loading occupancy...</p>
        ) : !data?.occupancy.length ? (
          <p className="text-sm text-stone-500">
            No scheduled vehicles found for {tripDate}.
          </p>
        ) : (
          <div className="space-y-4">
            {data.occupancy.map((item) => (
              <div
                key={item.schedule_id}
                className="rounded-xl border border-[#e7d8c3] bg-[#fbf8f3] p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                  <div>
                    <span className="font-bold text-[#162033]">
                      {item.vehicle_name}
                    </span>{" "}
                    <span className="text-xs text-stone-500">
                      ({item.registration_no}) &middot; {item.experience_title}
                    </span>
                  </div>
                  <span className="font-semibold text-[#162033]">
                    {item.booked_count} / {item.total_seats} seats (
                    {item.occupancy_percent}%)
                  </span>
                </div>
                <div className="mt-2.5 h-2.5 w-full overflow-hidden rounded-full bg-[#e7d8c3]">
                  <div
                    className="h-full rounded-full bg-[#b8502c] transition-all"
                    style={{ width: `${Math.min(100, item.occupancy_percent)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
