"use client";

import type { SeatMapItem, VehicleScheduleAvailability } from "@/lib/api";

interface SeatMapProps {
  schedule: VehicleScheduleAvailability;
  selectedSeats: string[];
  onToggleSeat: (seatNumber: string) => void;
}

function SeatButton({
  item,
  isSelected,
  onToggle,
}: {
  item: SeatMapItem;
  isSelected: boolean;
  onToggle: (seat: string) => void;
}) {
  const isAvailable = item.status === "AVAILABLE";

  let classes =
    "flex h-11 w-11 items-center justify-center rounded-lg border text-xs font-semibold transition";
  if (isSelected) {
    classes +=
      " border-[#b8502c] bg-[#b8502c] text-white shadow-sm ring-2 ring-[#b8502c]/30";
  } else if (isAvailable) {
    classes +=
      " border-[#d7c4a9] bg-white text-[#162033] hover:border-[#b8502c] hover:bg-[#fbf8f3]";
  } else if (item.status === "LOCKED") {
    classes +=
      " cursor-not-allowed border-amber-300 bg-amber-100 text-amber-800";
  } else {
    classes +=
      " cursor-not-allowed border-stone-300 bg-stone-200 text-stone-500 line-through";
  }

  return (
    <button
      type="button"
      disabled={!isAvailable}
      onClick={() => onToggle(item.seat_number)}
      title={`Seat ${item.seat_number} (${isSelected ? "Selected" : item.status})`}
      className={classes}
    >
      {item.seat_number}
    </button>
  );
}

export function SeatMap({ schedule, selectedSeats, onToggleSeat }: SeatMapProps) {
  const { vehicle_type, seat_map } = schedule;
  const is2Plus1 =
    vehicle_type === "BUS" ||
    vehicle_type === "TEMPO_TRAVELLER" ||
    schedule.layout_config?.pattern === "2+1";
  const is2Plus2 =
    vehicle_type === "CAR" || schedule.layout_config?.pattern === "2+2";

  if (is2Plus1) {
    const rows: SeatMapItem[][] = [];
    for (let i = 0; i < seat_map.length; i += 3) {
      rows.push(seat_map.slice(i, i + 3));
    }

    return (
      <div className="space-y-2.5 rounded-xl border border-[#e7d8c3] bg-[#fbf8f3] p-4">
        <div className="mb-3 flex items-center justify-between border-b border-dashed border-[#d7c4a9] pb-2 text-[11px] font-semibold uppercase tracking-wider text-stone-500">
          <span>Driver / Front</span>
          <span>2 + 1 Vista Dome Layout</span>
        </div>
        {rows.map((row, idx) => (
          <div key={idx} className="flex items-center justify-center gap-3">
            <div className="flex gap-2">
              {row.slice(0, 2).map((seat) => (
                <SeatButton
                  key={seat.seat_number}
                  item={seat}
                  isSelected={selectedSeats.includes(seat.seat_number)}
                  onToggle={onToggleSeat}
                />
              ))}
            </div>
            <div className="w-6 text-center text-[10px] text-stone-400">
              &middot;
            </div>
            <div className="flex gap-2">
              {row[2] ? (
                <SeatButton
                  item={row[2]}
                  isSelected={selectedSeats.includes(row[2].seat_number)}
                  onToggle={onToggleSeat}
                />
              ) : (
                <div className="h-11 w-11" />
              )}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (is2Plus2) {
    const rows: SeatMapItem[][] = [];
    for (let i = 0; i < seat_map.length; i += 4) {
      rows.push(seat_map.slice(i, i + 4));
    }
    return (
      <div className="space-y-2.5 rounded-xl border border-[#e7d8c3] bg-[#fbf8f3] p-4">
        <div className="mb-3 flex items-center justify-between border-b border-dashed border-[#d7c4a9] pb-2 text-[11px] font-semibold uppercase tracking-wider text-stone-500">
          <span>Front</span>
          <span>2 + 2 Cabin Layout</span>
        </div>
        {rows.map((row, idx) => (
          <div key={idx} className="flex items-center justify-center gap-4">
            <div className="flex gap-2">
              {row.slice(0, 2).map((seat) => (
                <SeatButton
                  key={seat.seat_number}
                  item={seat}
                  isSelected={selectedSeats.includes(seat.seat_number)}
                  onToggle={onToggleSeat}
                />
              ))}
            </div>
            <div className="flex gap-2">
              {row.slice(2, 4).map((seat) => (
                <SeatButton
                  key={seat.seat_number}
                  item={seat}
                  isSelected={selectedSeats.includes(seat.seat_number)}
                  onToggle={onToggleSeat}
                />
              ))}
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-[#e7d8c3] bg-[#fbf8f3] p-4">
      <div className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-stone-500">
        Seating Grid
      </div>
      <div className="grid grid-cols-4 gap-2.5 sm:grid-cols-6">
        {seat_map.map((seat) => (
          <SeatButton
            key={seat.seat_number}
            item={seat}
            isSelected={selectedSeats.includes(seat.seat_number)}
            onToggle={onToggleSeat}
          />
        ))}
      </div>
    </div>
  );
}
