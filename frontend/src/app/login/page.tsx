"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { sendGuestOtp, setGuestToken, verifyGuestOtp } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirectTo = searchParams.get("redirect") || "/book";

  const [step, setStep] = useState<"DETAILS" | "OTP">("DETAILS");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [roomNumber, setRoomNumber] = useState("");
  const [otp, setOtp] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  async function handleSendOtp(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!/^[6-9]\d{9}$/.test(phone.trim())) {
      setError("Please enter a valid 10-digit Indian mobile number.");
      return;
    }

    setLoading(true);
    try {
      await sendGuestOtp({
        full_name: fullName.trim(),
        email: email.trim() || undefined,
        phone: phone.trim(),
        room_number: roomNumber.trim() || undefined,
      });
      setStep("OTP");
      setCooldown(60);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send OTP.");
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyOtp(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!/^\d{6}$/.test(otp.trim())) {
      setError("Please enter the 6-digit OTP.");
      return;
    }

    setLoading(true);
    try {
      const res = await verifyGuestOtp({
        phone: phone.trim(),
        otp: otp.trim(),
      });
      setGuestToken(res.access_token);
      router.push(redirectTo);
    } catch (err) {
      setError(err instanceof Error ? err.message : "OTP verification failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-[#e7d8c3] bg-white p-6 shadow-sm sm:p-8">
        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#b8502c]">
          Guest Verification
        </p>
        <h1 className="mt-2 text-2xl font-bold text-[#162033]">
          {step === "DETAILS" ? "Sign in with Mobile OTP" : "Enter 6-Digit OTP"}
        </h1>
        <p className="mt-1 text-sm text-stone-600">
          {step === "DETAILS"
            ? "No password needed. Verify your mobile number to lock seats and receive your boarding pass."
            : `We sent a 6-digit verification code to +91 ${phone}.`}
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {step === "DETAILS" ? (
          <form onSubmit={handleSendOtp} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                Full Name *
              </label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Aarav Patel"
                className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none focus:border-[#b8502c]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                10-Digit Mobile Number *
              </label>
              <div className="mt-1.5 flex items-center rounded-xl border border-[#d7c4a9] focus-within:border-[#b8502c]">
                <span className="border-r border-[#e7d8c3] bg-[#fbf8f3] px-3 py-2.5 text-sm font-medium text-stone-600">
                  +91
                </span>
                <input
                  type="tel"
                  required
                  maxLength={10}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
                  placeholder="9876543210"
                  className="w-full rounded-r-xl px-3.5 py-2.5 text-sm outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                Email Address
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="aarav@example.com"
                className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none focus:border-[#b8502c]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                Tent / Room Number
              </label>
              <input
                type="text"
                value={roomNumber}
                onChange={(e) => setRoomNumber(e.target.value)}
                placeholder="e.g. T-104"
                className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-2.5 text-sm outline-none focus:border-[#b8502c]"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-[#b8502c] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#9c3f20] disabled:opacity-60"
            >
              {loading ? "Sending OTP..." : "Send OTP"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-600">
                6-Digit OTP *
              </label>
              <input
                type="text"
                required
                maxLength={6}
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                placeholder="123456"
                className="mt-1.5 w-full rounded-xl border border-[#d7c4a9] px-3.5 py-3 text-center text-lg font-bold tracking-[0.4em] outline-none focus:border-[#b8502c]"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-[#162033] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#b8502c] disabled:opacity-60"
            >
              {loading ? "Verifying..." : "Verify & Continue"}
            </button>

            <div className="flex items-center justify-between text-xs text-stone-600">
              <button
                type="button"
                onClick={() => setStep("DETAILS")}
                className="underline hover:text-[#b8502c]"
              >
                Change details
              </button>
              <button
                type="button"
                disabled={cooldown > 0 || loading}
                onClick={handleSendOtp}
                className="font-semibold text-[#b8502c] disabled:text-stone-400"
              >
                {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend OTP"}
              </button>
            </div>
          </form>
        )}
      </div>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-md px-4 py-12 text-center text-sm text-stone-500">
          Loading login...
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
