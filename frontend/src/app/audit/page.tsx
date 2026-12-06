"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import type { AuditLogRow } from "@/lib/types";

export default function AuditLogPage() {
  const [logs, setLogs] = useState<AuditLogRow[]>([]);
  const [entity, setEntity] = useState("");
  const [reconcile, setReconcile] = useState<{
    status: string;
    items_checked: number;
    invoices_checked: number;
    difference_count: number;
  } | null>(null);

  useEffect(() => {
    const params: Record<string, string> = {};
    if (entity) params.entity = entity;
    api.getAuditLogs(params).then(setLogs);
  }, [entity]);

  return (
    <AppShell
      allowedRoles={["admin", "accountant", "owner"]}
      title="Audit Log & Reconciliation"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center gap-2">
            <label className="text-xs font-semibold text-slate-600">Entity Filter:</label>
            <select
              value={entity}
              onChange={(e) => setEntity(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="">All Entities</option>
              <option value="order">order</option>
              <option value="invoice">invoice</option>
              <option value="credit_note">credit_note</option>
              <option value="payment">payment</option>
              <option value="production_run">production_run</option>
              <option value="purchase">purchase</option>
              <option value="stock_adjustment">stock_adjustment</option>
            </select>
          </div>

          <div className="flex items-center gap-3">
            {reconcile && (
              <span
                className={`rounded-full px-3 py-1 text-xs font-bold ${
                  reconcile.difference_count === 0
                    ? "bg-emerald-100 text-emerald-800"
                    : "bg-rose-100 text-rose-800"
                }`}
              >
                Reconcile: {reconcile.status.toUpperCase()} ({reconcile.items_checked} items,{" "}
                {reconcile.invoices_checked} invoices, {reconcile.difference_count} diffs)
              </span>
            )}
            <button
              type="button"
              onClick={() => api.reconcile().then(setReconcile)}
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Run Ledger Reconcile
            </button>
          </div>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Entity</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Before</th>
                <th className="px-4 py-3">After</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((l) => (
                <tr key={l.id} className="align-top">
                  <td className="px-4 py-3 font-mono text-slate-500">
                    {l.timestamp.replace("T", " ").slice(0, 19)}
                  </td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{l.username}</td>
                  <td className="px-4 py-3 font-mono">
                    {l.entity} #{l.entity_id}
                  </td>
                  <td className="px-4 py-3 font-bold text-slate-800">{l.action}</td>
                  <td className="max-w-xs px-4 py-3 font-mono text-[11px] text-slate-500">
                    {l.before_json ? JSON.stringify(l.before_json) : "-"}
                  </td>
                  <td className="max-w-xs px-4 py-3 font-mono text-[11px] text-slate-700">
                    {l.after_json ? JSON.stringify(l.after_json) : "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
