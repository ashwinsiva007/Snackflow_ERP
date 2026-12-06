"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { Order } from "@/lib/types";

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [customers, setCustomers] = useState<Record<number, string>>({});
  const [filter, setFilter] = useState("ALL");

  useEffect(() => {
    Promise.all([api.getOrders(), api.getCustomers()]).then(([ords, custs]) => {
      setOrders(ords);
      setCustomers(Object.fromEntries(custs.map((c) => [c.id, c.name])));
    });
  }, []);

  const visible =
    filter === "ALL" ? orders : orders.filter((o) => o.status === filter);

  return (
    <AppShell allowedRoles={["admin"]} title="Incoming Orders">
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {["ALL", "SUBMITTED", "PENDING_PRODUCTION", "APPROVED", "INVOICED", "DISPATCHED", "REJECTED"].map(
            (st) => (
              <button
                key={st}
                type="button"
                onClick={() => setFilter(st)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  filter === st
                    ? "bg-slate-900 text-white"
                    : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
                }`}
              >
                {st.replace(/_/g, " ")}
              </button>
            )
          )}
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Order No</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3 text-right">Packets</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visible.map((o) => (
                <tr key={o.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                    {o.order_number}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{o.order_date}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {customers[o.customer_id] || `Customer #${o.customer_id}`}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-700">
                    {o.lines.reduce((a, l) => a + Number(l.qty_packets), 0)}
                  </td>
                  <td className="px-4 py-3 text-right font-semibold text-slate-900">
                    ₹{o.total_amount}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={o.status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      href={`/admin/orders/${o.id}`}
                      className="text-xs font-semibold text-brand-600 hover:underline"
                    >
                      Manage →
                    </Link>
                  </td>
                </tr>
              ))}
              {visible.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    No orders in this filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
