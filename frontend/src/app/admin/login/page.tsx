"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { adminLogin, setAdminToken } from "@/lib/adminApi";

export default function AdminLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await adminLogin(email.trim(), password);
      setAdminToken(res.access_token);
      router.push("/admin/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid credentials.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-16 sm:px-6">
      <div className="rounded-2xl border border-[#e7d8c3] bg-white p-8 shadow-sm">
        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#b8502c]">
          Staff &amp; Operations
        </p>
        <h1 className="mt-2 text-2xl font-bold text-[#162033]">
          Admin Portal Sign In
        </h1>
        <p className="mt-1 text-sm text-stone-600">
          Authorized Travel Desk &amp; Super Admin access only.
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
              Admin Email
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@lallooji.com"
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none focus:border-[#b8502c]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none focus:border-[#b8502c]"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-[#162033] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#b8502c] disabled:opacity-60"
          >
            {loading ? "Signing in..." : "Sign In to Admin Portal"}
          </button>
        </form>
      </div>
    </main>
  );
}
