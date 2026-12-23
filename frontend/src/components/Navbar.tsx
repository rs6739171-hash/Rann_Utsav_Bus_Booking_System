"use client";

import Link from "next/link";

export function Navbar() {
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
          <Link href="/" className="transition hover:text-[#b8502c]">
            Experiences
          </Link>
          <Link href="/book" className="transition hover:text-[#b8502c]">
            Book Seats
          </Link>
          <Link
            href="/find-ticket"
            className="rounded-lg bg-[#162033] px-3.5 py-1.5 text-xs font-semibold text-[#fbf8f3] transition hover:bg-[#b8502c]"
          >
            Find My Ticket
          </Link>
        </nav>
      </div>
    </header>
  );
}
