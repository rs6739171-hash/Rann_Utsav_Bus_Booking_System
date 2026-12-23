"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { clearGuestToken, getGuestMe, getGuestToken, type GuestProfile } from "@/lib/api";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [guest, setGuest] = useState<GuestProfile | null>(null);

  useEffect(() => {
    const token = getGuestToken();
    if (!token) {
      setGuest(null);
      return;
    }
    getGuestMe()
      .then(setGuest)
      .catch(() => setGuest(null));
  }, [pathname]);

  function handleLogout() {
    clearGuestToken();
    setGuest(null);
    router.push("/");
  }

  return (
    <header className="sticky top-0 z-40 border-b border-[#e7d8c3] bg-[#fbf8f3]/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
        <Link href="/" className="flex flex-col">
          <span className="text-[11px] font-semibold uppercase tracking-[0.22em] text-[#b8502c]">
            Rann Utsav &middot; Dhordo
          </span>
          <span className="text-base font-bold tracking-tight text-[#162033] sm:text-lg">
            Lallooji &amp; Sons Vista Dome
          </span>
        </Link>

        <nav className="flex items-center gap-4 text-sm font-medium text-[#162033] sm:gap-6">
          <Link
            href="/"
            className="transition hover:text-[#b8502c]"
          >
            Experiences
          </Link>
          <Link
            href="/book"
            className="transition hover:text-[#b8502c]"
          >
            Book Seats
          </Link>
          <Link
            href="/my-bookings"
            className="transition hover:text-[#b8502c]"
          >
            My Bookings
          </Link>

          {guest ? (
            <div className="flex items-center gap-3">
              <span className="hidden rounded-full bg-[#f4ece0] px-3 py-1 text-xs font-semibold text-[#162033] sm:inline-block">
                {guest.full_name}
                {guest.room_number ? ` · Tent ${guest.room_number}` : ""}
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="rounded-lg border border-[#e7d8c3] px-3 py-1.5 text-xs font-semibold text-[#162033] transition hover:bg-[#f4ece0]"
              >
                Sign out
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="rounded-lg bg-[#162033] px-3.5 py-1.5 text-xs font-semibold text-[#fbf8f3] transition hover:bg-[#b8502c]"
            >
              Guest Login
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
