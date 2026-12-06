"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import type { SalesmanCustomerSummary } from "@/lib/types";

export default function SalesmanSummaryPage() {
  const [rows, setRows] = useState<SalesmanCustomerSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSalesmanSummary()
      .then(setRows)
      .catch(() => setError("Unable to load summary while offline."));
  }, []);

  const grandTotal = rows.reduce((a, r) => a + Number(r.total_amount), 0);

  return (
    <AppShell allowedRoles={["salesman"]} title="Customer Sales Summary">
      <div className="space-y-3">
        <div className="rounded-2xl bg-brand-600 p-4 text-white shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider opacity-85">
            My Total Sales
          </p>
          <p className="mt-1 text-2xl font-extrabold">₹{grandTotal.toFixed(2)}</p>
        </div>

        {error && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            {error}
          </div>
        )}

        {rows.map((r) => (
          <div
            key={r.customer_id}
            className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <div>
              <p className="text-sm font-bold text-slate-900">{r.customer_name}</p>
              <p className="text-xs text-slate-500">
                {r.order_count} order(s) • {r.total_qty_packets} packets
              </p>
            </div>
            <p className="text-base font-extrabold text-slate-900">₹{r.total_amount}</p>
          </div>
        ))}

        {rows.length === 0 && !error && (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
            No customer sales recorded yet.
          </div>
        )}
      </div>
    </AppShell>
  );
}
