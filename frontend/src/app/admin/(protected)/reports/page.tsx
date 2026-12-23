"use client";

import { useState } from "react";
import { downloadAdminReport } from "@/lib/adminApi";
import {
  BOOKING_END_DATE,
  EXPERIENCES,
  type ExperienceCode,
  getTodayISO,
} from "@/lib/experiences";

export default function AdminReportsPage() {
  const today = getTodayISO();
  const [tripDate, setTripDate] = useState(today);
  const [experienceCode, setExperienceCode] =
    useState<ExperienceCode>("DHOLAVIRA_AM");
  const [downloading, setDownloading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleDownload(key: string, path: string, filename: string) {
    setError(null);
    setDownloading(key);
    try {
      await downloadAdminReport(path, filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed.");
    } finally {
      setDownloading(null);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#162033]">
          Reports &amp; Boarding Manifests
        </h1>
        <p className="text-sm text-stone-600">
          One-click exports for accounting ledgers and printable departure
          boarding manifests.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Ledger Exports */}
      <section className="rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm">
        <h2 className="text-lg font-bold text-[#162033]">
          Bookings &amp; Revenue Ledger
        </h2>
        <p className="mt-1 text-sm text-stone-600">
          Export all reservations, guest details, seat numbers, GST amounts, and
          statuses.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <button
            type="button"
            disabled={downloading !== null}
            onClick={() =>
              handleDownload(
                "xlsx",
                "/api/v1/admin/reports/ledger.xlsx",
                "bookings-ledger.xlsx"
              )
            }
            className="rounded-xl bg-[#162033] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#b8502c] disabled:opacity-60"
          >
            {downloading === "xlsx"
              ? "Generating Excel..."
              : "Download Excel (.xlsx) Ledger"}
          </button>

          <button
            type="button"
            disabled={downloading !== null}
            onClick={() =>
              handleDownload(
                "csv",
                "/api/v1/admin/reports/ledger.csv",
                "bookings-ledger.csv"
              )
            }
            className="rounded-xl border border-[#d7c4a9] px-5 py-2.5 text-sm font-semibold text-[#162033] transition hover:bg-[#fbf8f3] disabled:opacity-60"
          >
            {downloading === "csv" ? "Generating CSV..." : "Download CSV Export"}
          </button>
        </div>
      </section>

      {/* Printable Manifest PDF */}
      <section className="rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm">
        <h2 className="text-lg font-bold text-[#162033]">
          Printable Boarding Manifest (PDF)
        </h2>
        <p className="mt-1 text-sm text-stone-600">
          Generate a confirmed passenger manifest for the travel desk and coach
          captain.
        </p>

        <div className="mt-5 grid max-w-xl gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-500">
              Trip Date
            </label>
            <input
              type="date"
              value={tripDate}
              max={BOOKING_END_DATE}
              onChange={(e) => setTripDate(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] bg-[#fbf8f3] px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-500">
              Experience
            </label>
            <select
              value={experienceCode}
              onChange={(e) =>
                setExperienceCode(e.target.value as ExperienceCode)
              }
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] bg-[#fbf8f3] px-3.5 py-2.5 text-sm"
            >
              {EXPERIENCES.map((exp) => (
                <option key={exp.code} value={exp.code}>
                  {exp.title}
                </option>
              ))}
            </select>
          </div>
        </div>

        <button
          type="button"
          disabled={downloading !== null}
          onClick={() =>
            handleDownload(
              "manifest",
              `/api/v1/admin/reports/manifest.pdf?trip_date=${tripDate}&experience_code=${experienceCode}`,
              `manifest-${experienceCode}-${tripDate}.pdf`
            )
          }
          className="mt-5 rounded-xl bg-[#b8502c] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#9c3f20] disabled:opacity-60"
        >
          {downloading === "manifest"
            ? "Generating Manifest..."
            : "Download Boarding Manifest PDF"}
        </button>
      </section>
    </div>
  );
}
