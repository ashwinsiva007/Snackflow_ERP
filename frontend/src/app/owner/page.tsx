"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, IndianRupee, TrendingUp } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { OutstandingSummary, OwnerDashboardData } from "@/lib/types";

export default function OwnerDashboardPage() {
  const [data, setData] = useState<OwnerDashboardData | null>(null);
  const [outstanding, setOutstanding] = useState<OutstandingSummary | null>(null);

  useEffect(() => {
    Promise.all([api.getOwnerDashboard(), api.getOutstanding()]).then(
      ([dash, out]) => {
        setData(dash);
        setOutstanding(out);
      }
    );
  }, []);

  if (!data) {
    return (
      <AppShell allowedRoles={["owner", "admin", "accountant"]} title="Owner Dashboard">
        <p className="text-sm text-slate-500">Loading dashboard...</p>
      </AppShell>
    );
  }

  return (
    <AppShell allowedRoles={["owner", "admin", "accountant"]} title="Owner Executive Dashboard">
      <div className="space-y-6">
        {/* Top KPIs */}
        <div className="grid gap-4 md:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>TODAY&apos;S ORDERS</span>
              <TrendingUp className="h-4 w-4 text-brand-600" />
            </div>
            <p className="mt-2 text-2xl font-extrabold text-slate-900">
              {data.today_orders.count}
            </p>
            <p className="text-xs text-slate-600">Value: ₹{data.today_orders.total_amount}</p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>OUTSTANDING DUES</span>
              <IndianRupee className="h-4 w-4 text-rose-600" />
            </div>
            <p className="mt-2 text-2xl font-extrabold text-rose-700">
              ₹{data.total_outstanding_dues}
            </p>
            <p className="text-xs text-slate-500">Across unpaid invoices</p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>LOW-STOCK ALERTS</span>
              <AlertTriangle className="h-4 w-4 text-amber-600" />
            </div>
            <p className="mt-2 text-2xl font-extrabold text-amber-700">
              {data.low_stock_alerts.length}
            </p>
            <p className="text-xs text-slate-500">Items at or below reorder</p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>VARIANCE ALERTS</span>
              <AlertTriangle className="h-4 w-4 text-rose-600" />
            </div>
            <p className="mt-2 text-2xl font-extrabold text-rose-700">
              {data.variance_alerts.length}
            </p>
            <p className="text-xs text-slate-500">Flagged production runs</p>
          </div>
        </div>

        {/* Product Margins & Variance Alerts */}
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">
              Cost per Packet &amp; Product Margin
            </h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2">Product</th>
                    <th className="py-2 text-right">Selling</th>
                    <th className="py-2 text-right">Cost/Pkt</th>
                    <th className="py-2 text-right">Margin</th>
                    <th className="py-2 text-right">Margin %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.latest_product_margins.map((m) => (
                    <tr key={m.item_id}>
                      <td className="py-2.5 font-semibold text-slate-900">
                        {m.product_name}
                      </td>
                      <td className="py-2.5 text-right">₹{m.selling_price}</td>
                      <td className="py-2.5 text-right font-semibold">₹{m.cost_per_packet}</td>
                      <td className="py-2.5 text-right font-bold text-emerald-700">
                        ₹{m.margin_per_packet}
                      </td>
                      <td className="py-2.5 text-right">{m.margin_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">Production Variance Alerts</h2>
            <div className="mt-3 space-y-2.5">
              {data.variance_alerts.map((v) => (
                <div
                  key={v.run_id}
                  className="rounded-lg border border-rose-200 bg-rose-50/70 p-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-slate-900">
                      {v.run_number} • {v.product_name}
                    </span>
                    {v.yield_flagged && (
                      <span className="rounded-full bg-rose-600 px-2 py-0.5 font-bold text-white">
                        Yield {v.yield_variance_pct}%
                      </span>
                    )}
                  </div>
                  {v.flagged_inputs.length > 0 && (
                    <p className="mt-1 text-rose-800">
                      Inputs:{" "}
                      {v.flagged_inputs
                        .map((i) => `${i.item_name} (${i.variance_pct}%)`)
                        .join(", ")}
                    </p>
                  )}
                </div>
              ))}
              {data.variance_alerts.length === 0 && (
                <p className="text-xs text-slate-500">No variance alerts.</p>
              )}
            </div>
          </div>
        </div>

        {/* Stock Levels + Customer Ageing */}
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">Stock Levels vs Reorder</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2">Item</th>
                    <th className="py-2">Type</th>
                    <th className="py-2 text-right">Closing</th>
                    <th className="py-2 text-right">Alert</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.stock_levels.map((s) => (
                    <tr key={s.item_id}>
                      <td className="py-2 font-medium text-slate-900">{s.name}</td>
                      <td className="py-2 text-xs text-slate-500">{s.item_type}</td>
                      <td className="py-2 text-right font-bold">{s.closing}</td>
                      <td className="py-2 text-right">
                        {s.below_reorder_level ? (
                          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-bold text-amber-800">
                            LOW
                          </span>
                        ) : (
                          <span className="text-xs text-emerald-700">OK</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">
              Outstanding Dues &amp; Ageing Buckets
            </h2>
            {outstanding && (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2">Customer</th>
                      <th className="py-2 text-right">Due</th>
                      <th className="py-2 text-right">0-30d</th>
                      <th className="py-2 text-right">31-60d</th>
                      <th className="py-2 text-right">61+d</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {outstanding.customers.map((c) => (
                      <tr key={c.customer_id}>
                        <td className="py-2 font-medium text-slate-900">{c.customer_name}</td>
                        <td className="py-2 text-right font-bold text-rose-700">
                          ₹{c.outstanding_amount}
                        </td>
                        <td className="py-2 text-right">₹{c.ageing.bucket_0_30}</td>
                        <td className="py-2 text-right">₹{c.ageing.bucket_31_60}</td>
                        <td className="py-2 text-right">
                          ₹
                          {(
                            Number(c.ageing.bucket_61_90) +
                            Number(c.ageing.bucket_90_plus)
                          ).toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* Today's Orders */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900">Today&apos;s Orders</h2>
          <div className="mt-3 flex flex-wrap gap-3">
            {data.today_orders.orders.map((o) => (
              <div
                key={o.id}
                className="flex items-center gap-3 rounded-lg border border-slate-200 px-3 py-2 text-xs"
              >
                <span className="font-mono font-bold">{o.order_number}</span>
                <StatusBadge status={o.status} />
                <span className="font-bold">₹{o.total_amount}</span>
              </div>
            ))}
            {data.today_orders.orders.length === 0 && (
              <p className="text-xs text-slate-500">No orders placed today yet.</p>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
