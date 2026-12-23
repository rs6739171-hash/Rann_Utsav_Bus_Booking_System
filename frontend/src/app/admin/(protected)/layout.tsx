"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  type AdminProfile,
  clearAdminToken,
  getAdminMe,
  getAdminToken,
} from "@/lib/adminApi";

const NAV_ITEMS = [
  { href: "/admin/dashboard", label: "Dashboard" },
  { href: "/admin/bookings", label: "Bookings & Refunds" },
  { href: "/admin/fleet", label: "Fleet & Schedules" },
  { href: "/admin/reports", label: "Reports & Manifests" },
];

export default function AdminProtectedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [admin, setAdmin] = useState<AdminProfile | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    if (!getAdminToken()) {
      router.replace("/admin/login");
      return;
    }
    getAdminMe()
      .then((profile) => {
        setAdmin(profile);
        setChecking(false);
      })
      .catch(() => {
        clearAdminToken();
        router.replace("/admin/login");
      });
  }, [router]);

  if (checking || !admin) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-16 text-center text-sm text-stone-500">
        Verifying admin session...
      </div>
    );
  }

  return (
    <div className="mx-auto flex min-h-[calc(100vh-65px)] max-w-7xl flex-col gap-6 px-4 py-8 sm:px-6 lg:flex-row">
      <aside className="w-full shrink-0 rounded-2xl border border-[#e7d8c3] bg-[#162033] p-5 text-[#fbf8f3] lg:w-64">
        <div className="border-b border-white/10 pb-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#e7b875]">
            {admin.role}
          </p>
          <p className="mt-1 font-bold">{admin.full_name}</p>
          <p className="text-xs text-stone-300">{admin.email}</p>
        </div>

        <nav className="mt-4 space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`block rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? "bg-[#b8502c] text-white"
                    : "text-stone-200 hover:bg-white/10"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <button
          type="button"
          onClick={() => {
            clearAdminToken();
            router.push("/admin/login");
          }}
          className="mt-6 w-full rounded-xl border border-white/20 px-3.5 py-2 text-xs font-semibold text-stone-200 transition hover:bg-white/10"
        >
          Sign Out
        </button>
      </aside>

      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}
