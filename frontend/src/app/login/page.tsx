"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError } from "@/lib/api";
import { roleHomePath, useAuth } from "@/lib/auth";

const DEMO_ACCOUNTS = [
  { role: "Admin", username: "admin", password: "admin123", desc: "Orders, Invoices, Masters, Payments" },
  { role: "Salesman A", username: "salesman_a", password: "sales123", desc: "Mobile PWA (Retailer A)" },
  { role: "Salesman B", username: "salesman_b", password: "sales123", desc: "Mobile PWA (Distributor B)" },
  { role: "Production", username: "production", password: "prod123", desc: "Purchases, Production Runs, Dispatch" },
  { role: "Accountant", username: "accountant", password: "acct123", desc: "Reports Hub, Stock, Audit Log" },
  { role: "Owner", username: "owner", password: "owner123", desc: "Executive Dashboard & Margins" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const me = await login(username.trim(), password);
      router.push(roleHomePath(me.role));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 p-4">
      <div className="grid w-full max-w-4xl gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-6 flex items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/logo.png"
              alt="SnackFlow ERP logo"
              className="h-12 w-12 shrink-0 object-contain"
            />
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-brand-600">
                SnackFlow ERP
              </p>
              <h1 className="text-2xl font-bold text-slate-900">Sign in</h1>
              <p className="text-sm text-slate-600">
                Order-to-Audit system for South Indian snack manufacturing
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700" htmlFor="username">
                Username
              </label>
              <input
                id="username"
                name="username"
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
                placeholder="e.g. salesman_a"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700" htmlFor="password">
                Password
              </label>
              <input
                id="password"
                name="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
                placeholder="••••••••"
              />
            </div>

            {error && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-700 disabled:opacity-60"
            >
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-700">
            Evaluator Demo Logins
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Click any role below to prefill credentials.
          </p>
          <div className="mt-4 space-y-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.username}
                type="button"
                onClick={() => {
                  setUsername(acc.username);
                  setPassword(acc.password);
                }}
                className="flex w-full items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-left transition hover:border-brand-300 hover:bg-brand-50/40"
              >
                <div>
                  <p className="text-sm font-semibold text-slate-900">{acc.role}</p>
                  <p className="text-xs text-slate-500">{acc.desc}</p>
                </div>
                <div className="text-right font-mono text-xs text-slate-700">
                  <div>{acc.username}</div>
                  <div className="text-slate-400">{acc.password}</div>
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
