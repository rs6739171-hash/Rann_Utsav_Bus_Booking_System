"use client";

import { useCallback, useEffect, useState } from "react";
import {
  assignVehicleToDates,
  createAdminVehiclesBulk,
  getAdminVehicles,
  toggleVehicleActive,
  type VehicleRecord,
} from "@/lib/adminApi";
import {
  BOOKING_END_DATE,
  EXPERIENCES,
  type ExperienceCode,
  getTodayISO,
} from "@/lib/experiences";

interface DraftVehicle {
  vehicle_type: "BUS" | "TEMPO_TRAVELLER" | "CAR" | "OTHERS";
  custom_type_label: string;
  registration_no: string;
  name: string;
  total_seats: string;
  custom_seats_csv: string;
}

const emptyDraft = (): DraftVehicle => ({
  vehicle_type: "TEMPO_TRAVELLER",
  custom_type_label: "",
  registration_no: "",
  name: "",
  total_seats: "12",
  custom_seats_csv: "",
});

export default function AdminFleetPage() {
  const today = getTodayISO();
  const [vehicles, setVehicles] = useState<VehicleRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // Bulk/Single Add Vehicle Form
  const [drafts, setDrafts] = useState<DraftVehicle[]>([emptyDraft()]);
  const [savingVehicles, setSavingVehicles] = useState(false);

  // Assign Vehicle Modal
  const [assignModalVehicle, setAssignModalVehicle] =
    useState<VehicleRecord | null>(null);
  const [assignExp, setAssignExp] = useState<ExperienceCode>("DHOLAVIRA_AM");
  const [startDate, setStartDate] = useState(today);
  const [endDate, setEndDate] = useState(today);
  const [assigning, setAssigning] = useState(false);

  const loadVehicles = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setVehicles(await getAdminVehicles());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load vehicles.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadVehicles();
  }, [loadVehicles]);

  function updateDraft(idx: number, patch: Partial<DraftVehicle>) {
    setDrafts((prev) =>
      prev.map((d, i) => (i === idx ? { ...d, ...patch } : d))
    );
  }

  async function handleAddVehicles(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSavingVehicles(true);
    try {
      const payload = drafts.map((d) => {
        const seatList = d.custom_seats_csv
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);
        return {
          vehicle_type: d.vehicle_type,
          custom_type_label:
            d.vehicle_type === "OTHERS" ? d.custom_type_label.trim() : undefined,
          registration_no: d.registration_no.trim().toUpperCase(),
          name: d.name.trim(),
          total_seats: Number(d.total_seats),
          seat_numbers: seatList.length > 0 ? seatList : undefined,
        };
      });
      const created = await createAdminVehiclesBulk(payload);
      setMessage(`Added ${created.length} vehicle(s) to fleet.`);
      setDrafts([emptyDraft()]);
      await loadVehicles();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add vehicles.");
    } finally {
      setSavingVehicles(false);
    }
  }

  async function handleToggleActive(v: VehicleRecord) {
    setError(null);
    try {
      await toggleVehicleActive(v.id, !v.is_active);
      await loadVehicles();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update vehicle.");
    }
  }

  async function handleAssignSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!assignModalVehicle) return;
    setAssigning(true);
    setError(null);
    setMessage(null);
    try {
      const res = await assignVehicleToDates({
        vehicle_id: assignModalVehicle.id,
        experience_code: assignExp,
        start_date: startDate,
        end_date: endDate,
      });
      setMessage(
        `Assigned ${assignModalVehicle.name} to ${res.assigned_count} schedule date(s).`
      );
      setAssignModalVehicle(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assignment failed.");
    } finally {
      setAssigning(false);
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-[#162033]">
          Fleet &amp; Schedule Management
        </h1>
        <p className="text-sm text-stone-600">
          Add buses, tempo travellers, cars, or custom vehicles and assign them
          to departure dates.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {message}
        </div>
      )}

      {/* Vehicle List */}
      <section className="rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-lg font-bold text-[#162033]">Fleet Roster</h2>
        {loading ? (
          <p className="text-sm text-stone-500">Loading fleet...</p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {vehicles.map((v) => (
              <div
                key={v.id}
                className="flex flex-col justify-between gap-3 rounded-xl border border-[#e7d8c3] bg-[#fbf8f3] p-4"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-[#162033] px-2.5 py-0.5 text-[11px] font-semibold text-white">
                      {v.custom_type_label || v.vehicle_type}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleToggleActive(v)}
                      className={`rounded-full px-3 py-0.5 text-[11px] font-semibold ${
                        v.is_active
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-stone-200 text-stone-600"
                      }`}
                    >
                      {v.is_active ? "Active" : "Inactive"}
                    </button>
                  </div>
                  <h3 className="mt-2 font-bold text-[#162033]">{v.name}</h3>
                  <p className="text-xs text-stone-600">
                    Reg: {v.registration_no} &middot; {v.total_seats} seats
                  </p>
                </div>

                <button
                  type="button"
                  disabled={!v.is_active}
                  onClick={() => setAssignModalVehicle(v)}
                  className="rounded-lg border border-[#b8502c] px-3 py-1.5 text-xs font-semibold text-[#b8502c] transition hover:bg-[#b8502c] hover:text-white disabled:opacity-40"
                >
                  Assign Vehicle to Date(s)
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Add Vehicle(s) Form */}
      <section className="rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold text-[#162033]">
            Add Vehicle(s)
          </h2>
          <button
            type="button"
            onClick={() => setDrafts((prev) => [...prev, emptyDraft()])}
            className="rounded-lg border border-[#d7c4a9] px-3 py-1.5 text-xs font-semibold text-[#162033] hover:bg-[#fbf8f3]"
          >
            + Add Another Row
          </button>
        </div>

        <form onSubmit={handleAddVehicles} className="space-y-4">
          {drafts.map((d, idx) => (
            <div
              key={idx}
              className="grid gap-3 rounded-xl border border-[#e7d8c3] bg-[#fbf8f3] p-4 sm:grid-cols-2 lg:grid-cols-3"
            >
              <div>
                <label className="block text-xs font-semibold text-stone-600">
                  Vehicle Type *
                </label>
                <select
                  value={d.vehicle_type}
                  onChange={(e) =>
                    updateDraft(idx, {
                      vehicle_type: e.target.value as DraftVehicle["vehicle_type"],
                    })
                  }
                  className="mt-1 w-full rounded-lg border border-[#d7c4a9] bg-white px-3 py-2 text-sm"
                >
                  <option value="BUS">Bus</option>
                  <option value="TEMPO_TRAVELLER">Tempo Traveller</option>
                  <option value="CAR">Car</option>
                  <option value="OTHERS">Others</option>
                </select>
              </div>

              {d.vehicle_type === "OTHERS" && (
                <div>
                  <label className="block text-xs font-semibold text-stone-600">
                    Custom Type Label *
                  </label>
                  <input
                    type="text"
                    required
                    value={d.custom_type_label}
                    onChange={(e) =>
                      updateDraft(idx, { custom_type_label: e.target.value })
                    }
                    placeholder="e.g. 4x4 Desert Safari"
                    className="mt-1 w-full rounded-lg border border-[#d7c4a9] bg-white px-3 py-2 text-sm"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-stone-600">
                  Registration No. *
                </label>
                <input
                  type="text"
                  required
                  value={d.registration_no}
                  onChange={(e) =>
                    updateDraft(idx, { registration_no: e.target.value })
                  }
                  placeholder="GJ18TT1212"
                  className="mt-1 w-full rounded-lg border border-[#d7c4a9] bg-white px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-600">
                  Vehicle Name *
                </label>
                <input
                  type="text"
                  required
                  value={d.name}
                  onChange={(e) => updateDraft(idx, { name: e.target.value })}
                  placeholder="Vista Tempo Traveller 1"
                  className="mt-1 w-full rounded-lg border border-[#d7c4a9] bg-white px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-600">
                  Total Seats *
                </label>
                <input
                  type="number"
                  min={1}
                  required
                  value={d.total_seats}
                  onChange={(e) =>
                    updateDraft(idx, { total_seats: e.target.value })
                  }
                  className="mt-1 w-full rounded-lg border border-[#d7c4a9] bg-white px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-600">
                  Custom Seat Numbers (comma-separated, optional)
                </label>
                <input
                  type="text"
                  value={d.custom_seats_csv}
                  onChange={(e) =>
                    updateDraft(idx, { custom_seats_csv: e.target.value })
                  }
                  placeholder="Leave blank for 1..N"
                  className="mt-1 w-full rounded-lg border border-[#d7c4a9] bg-white px-3 py-2 text-sm"
                />
              </div>
            </div>
          ))}

          <button
            type="submit"
            disabled={savingVehicles}
            className="rounded-xl bg-[#b8502c] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#9c3f20] disabled:opacity-60"
          >
            {savingVehicles ? "Saving..." : "Save Vehicle(s)"}
          </button>
        </form>
      </section>

      {/* Assign Vehicle Modal */}
      {assignModalVehicle && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-[#162033]">
              Assign {assignModalVehicle.name}
            </h2>
            <p className="mt-1 text-xs text-stone-500">
              Schedule this vehicle for an experience up to 28th Feb 2027.
            </p>

            <form onSubmit={handleAssignSubmit} className="mt-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                  Experience
                </label>
                <select
                  value={assignExp}
                  onChange={(e) =>
                    setAssignExp(e.target.value as ExperienceCode)
                  }
                  className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm"
                >
                  {EXPERIENCES.map((exp) => (
                    <option key={exp.code} value={exp.code}>
                      {exp.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                    Start Date
                  </label>
                  <input
                    type="date"
                    required
                    min={today}
                    max={BOOKING_END_DATE}
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                    End Date
                  </label>
                  <input
                    type="date"
                    required
                    min={startDate}
                    max={BOOKING_END_DATE}
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setAssignModalVehicle(null)}
                  className="rounded-xl border border-[#d7c4a9] px-4 py-2 text-sm font-semibold text-stone-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={assigning}
                  className="rounded-xl bg-[#162033] px-4 py-2 text-sm font-semibold text-white hover:bg-[#b8502c] disabled:opacity-60"
                >
                  {assigning ? "Assigning..." : "Assign Schedule"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
