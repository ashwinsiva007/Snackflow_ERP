"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import {
  cacheCatalog,
  getPendingOfflineOrders,
  type PendingOfflineOrder,
  readCachedCatalog,
  syncPendingOfflineOrders,
} from "@/lib/offlineDb";
import type { Customer, Order } from "@/lib/types";

export default function SalesmanOrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [pending, setPending] = useState<PendingOfflineOrder[]>([]);
  const [customers, setCustomers] = useState<Record<number, string>>({});
  const [syncing, setSyncing] = useState(false);

  const loadData = useCallback(async () => {
    const queued = await getPendingOfflineOrders();
    setPending(queued);
    try {
      const [ords, custs] = await Promise.all([api.getOrders(), api.getCustomers()]);
      setOrders(ords);
      setCustomers(Object.fromEntries(custs.map((c) => [c.id, c.name])));
      await cacheCatalog({ orders: ords, customers: custs });
    } catch {
      const [cOrds, cCusts] = await Promise.all([
        readCachedCatalog<Order[]>("orders"),
        readCachedCatalog<Customer[]>("customers"),
      ]);
      if (cOrds) setOrders(cOrds);
      if (cCusts) setCustomers(Object.fromEntries(cCusts.map((c) => [c.id, c.name])));
    }
  }, []);

  const handleSync = useCallback(async () => {
    setSyncing(true);
    try {
      await syncPendingOfflineOrders();
      await loadData();
    } finally {
      setSyncing(false);
    }
  }, [loadData]);

  useEffect(() => {
    loadData();
    const onOnline = () => {
      handleSync();
    };
    window.addEventListener("online", onOnline);
    return () => window.removeEventListener("online", onOnline);
  }, [loadData, handleSync]);

  return (
    <AppShell allowedRoles={["salesman"]} title="My Orders">
      <div className="space-y-3">
        {pending.length > 0 && (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-3.5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-bold text-amber-900">
                  {pending.length} Offline Order(s) Pending Sync
                </p>
                <p className="text-xs text-amber-800">
                  Will auto-sync when connectivity returns.
                </p>
              </div>
              <button
                type="button"
                onClick={handleSync}
                disabled={syncing}
                className="inline-flex items-center gap-1 rounded-xl bg-amber-600 px-3 py-2 text-xs font-bold text-white"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
                Sync Now
              </button>
            </div>
            <div className="mt-2.5 space-y-2">
              {pending.map((p) => (
                <div
                  key={p.client_uuid}
                  className="flex items-center justify-between rounded-xl bg-white px-3 py-2.5 shadow-sm"
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{p.customer_name}</p>
                    <p className="text-xs text-slate-500">
                      {p.lines.map((l) => `${l.item_name} x ${l.qty}`).join(", ")}
                    </p>
                  </div>
                  <div className="text-right">
                    <StatusBadge status="PENDING_SYNC" />
                    <p className="mt-1 text-xs font-bold text-slate-900">₹{p.total_amount}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {orders.map((o) => (
          <div
            key={o.id}
            className="rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm"
          >
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-mono font-semibold text-slate-500">
                  {o.order_number} • {o.order_date}
                </p>
                <p className="text-sm font-bold text-slate-900">
                  {customers[o.customer_id] || `Customer #${o.customer_id}`}
                </p>
              </div>
              <StatusBadge status={o.status} />
            </div>

            <div className="mt-2 flex items-center justify-between border-t border-slate-100 pt-2 text-xs text-slate-600">
              <span>
                {o.lines.reduce((acc, l) => acc + Number(l.qty_packets), 0)} packets
              </span>
              <span className="text-sm font-extrabold text-slate-900">
                ₹{o.total_amount}
              </span>
            </div>
            {o.rejection_reason && (
              <p className="mt-1.5 text-xs text-rose-700">
                Reason: {o.rejection_reason}
              </p>
            )}
          </div>
        ))}

        {orders.length === 0 && pending.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
            No orders placed yet. Tap &ldquo;New Order&rdquo; below to start.
          </div>
        )}
      </div>
    </AppShell>
  );
}
