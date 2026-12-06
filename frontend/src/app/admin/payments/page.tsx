"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import type { Customer, OutstandingSummary, Payment } from "@/lib/types";

export default function AdminPaymentsPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [outstanding, setOutstanding] = useState<OutstandingSummary | null>(null);
  const [payments, setPayments] = useState<Payment[]>([]);

  const [customerId, setCustomerId] = useState<number>(0);
  const [invoiceId, setInvoiceId] = useState<number>(0);
  const [amount, setAmount] = useState("");
  const [mode, setMode] = useState("UPI");
  const [reference, setReference] = useState("");
  const [msg, setMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const load = useCallback(async () => {
    const [custs, out, pays] = await Promise.all([
      api.getCustomers(),
      api.getOutstanding(),
      api.getPayments(),
    ]);
    setCustomers(custs);
    setOutstanding(out);
    setPayments(pays);
    if (custs.length > 0 && customerId === 0) setCustomerId(custs[0].id);
  }, [customerId]);

  useEffect(() => {
    load();
  }, [load]);

  const customerOpenInvoices =
    outstanding?.invoices.filter(
      (i) => i.customer_id === customerId && Number(i.outstanding_amount) > 0
    ) || [];

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createPayment({
        customer_id: customerId,
        amount,
        mode,
        reference: reference || undefined,
        invoice_id: invoiceId > 0 ? invoiceId : undefined,
      });
      setAmount("");
      setReference("");
      setInvoiceId(0);
      await load();
      setMsg({ type: "ok", text: "Payment recorded and allocated." });
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Failed" });
    }
  }

  return (
    <AppShell allowedRoles={["admin"]} title="Payments & Customer Outstanding">
      <div className="space-y-6">
        <form
          onSubmit={handleSubmit}
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <h2 className="text-sm font-bold text-slate-900">Record Customer Payment</h2>
          <div className="mt-4 grid gap-4 md:grid-cols-5">
            <div>
              <label className="text-xs font-semibold text-slate-600">Customer</label>
              <select
                value={customerId}
                onChange={(e) => {
                  setCustomerId(Number(e.target.value));
                  setInvoiceId(0);
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-600">Allocate to Invoice</label>
              <select
                value={invoiceId}
                onChange={(e) => setInvoiceId(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value={0}>Unallocated (On Account)</option>
                {customerOpenInvoices.map((inv) => (
                  <option key={inv.invoice_id} value={inv.invoice_id}>
                    {inv.invoice_number} (Due ₹{inv.outstanding_amount})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-600">Amount (₹)</label>
              <input
                type="number"
                step="0.01"
                required
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="4000.00"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-600">Mode</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {["UPI", "CASH", "NEFT_RTGS", "CHEQUE", "BANK_TRANSFER"].map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-600">Reference</label>
              <input
                type="text"
                value={reference}
                onChange={(e) => setReference(e.target.value)}
                placeholder="UTR / Ref"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="mt-4 flex items-center gap-4">
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Record Payment
            </button>
            {msg && (
              <span
                className={`text-sm font-medium ${
                  msg.type === "ok" ? "text-emerald-700" : "text-rose-700"
                }`}
              >
                {msg.text}
              </span>
            )}
          </div>
        </form>

        {/* Outstanding & Ageing */}
        {outstanding && (
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">
                Customer Outstanding &amp; Ageing (As of {outstanding.as_of_date})
              </h2>
              <span className="text-base font-extrabold text-slate-900">
                Total Due: ₹{outstanding.total_outstanding}
              </span>
            </div>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2">Customer</th>
                    <th className="py-2 text-right">Invoiced</th>
                    <th className="py-2 text-right">Paid</th>
                    <th className="py-2 text-right">Outstanding</th>
                    <th className="py-2 text-right">0-30d</th>
                    <th className="py-2 text-right">31-60d</th>
                    <th className="py-2 text-right">61-90d</th>
                    <th className="py-2 text-right">90+d</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {outstanding.customers.map((c) => (
                    <tr key={c.customer_id}>
                      <td className="py-2.5 font-semibold text-slate-900">{c.customer_name}</td>
                      <td className="py-2.5 text-right">₹{c.total_invoiced}</td>
                      <td className="py-2.5 text-right">₹{c.total_allocated_paid}</td>
                      <td className="py-2.5 text-right font-bold text-rose-700">
                        ₹{c.outstanding_amount}
                      </td>
                      <td className="py-2.5 text-right">₹{c.ageing.bucket_0_30}</td>
                      <td className="py-2.5 text-right">₹{c.ageing.bucket_31_60}</td>
                      <td className="py-2.5 text-right">₹{c.ageing.bucket_61_90}</td>
                      <td className="py-2.5 text-right">₹{c.ageing.bucket_90_plus}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Recent Payments */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900">Recent Collections</h2>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2">Payment No</th>
                  <th className="py-2">Date</th>
                  <th className="py-2">Mode</th>
                  <th className="py-2">Reference</th>
                  <th className="py-2 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5 font-mono font-semibold">{p.payment_number}</td>
                    <td className="py-2.5">{p.payment_date}</td>
                    <td className="py-2.5">{p.mode}</td>
                    <td className="py-2.5 text-slate-500">{p.reference || "-"}</td>
                    <td className="py-2.5 text-right font-bold">₹{p.amount}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
