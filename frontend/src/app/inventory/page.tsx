"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import type { StockLedgerRow, StockSummaryItem } from "@/lib/types";

export default function InventoryPage() {
  const [byType, setByType] = useState<Record<string, StockSummaryItem[]>>({});
  const [items, setItems] = useState<StockSummaryItem[]>([]);
  const [selectedItemId, setSelectedItemId] = useState<number>(0);
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [ledger, setLedger] = useState<StockLedgerRow[]>([]);

  useEffect(() => {
    api.getStockSummary().then((res) => {
      setByType(res.by_type);
      setItems(res.items);
      if (res.items.length > 0) setSelectedItemId(res.items[0].item_id);
    });
  }, []);

  useEffect(() => {
    if (!selectedItemId) return;
    api
      .getStockLedger(selectedItemId, fromDate || undefined, toDate || undefined)
      .then(setLedger);
  }, [selectedItemId, fromDate, toDate]);

  function sourceHref(row: StockLedgerRow): string | null {
    if (
      row.source_type === "PRODUCTION_ISSUE" ||
      row.source_type === "PRODUCTION_OUTPUT" ||
      row.source_type === "PRODUCTION_WASTE"
    ) {
      return `/production/runs/${row.source_id}`;
    }
    if (row.source_type === "DISPATCH") {
      return `/admin/invoices`;
    }
    return null;
  }

  return (
    <AppShell
      allowedRoles={["admin", "production", "accountant", "owner"]}
      title="Inventory & Stock Ledger"
    >
      <div className="space-y-6">
        {(["RAW", "PACKAGING", "FINISHED"] as const).map((group) => {
          const rows = byType[group] || [];
          return (
            <div
              key={group}
              className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm"
            >
              <div className="border-b border-slate-200 bg-slate-50 px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-slate-700">
                {group} Stock Summary
              </div>
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">Item</th>
                    <th className="px-4 py-2.5">Unit</th>
                    <th className="px-4 py-2.5 text-right">Opening</th>
                    <th className="px-4 py-2.5 text-right">Receipts</th>
                    <th className="px-4 py-2.5 text-right">Issues</th>
                    <th className="px-4 py-2.5 text-right">Adj</th>
                    <th className="px-4 py-2.5 text-right">Closing</th>
                    <th className="px-4 py-2.5 text-right">Avg Rate</th>
                    <th className="px-4 py-2.5 text-right">Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((r) => (
                    <tr
                      key={r.item_id}
                      onClick={() => setSelectedItemId(r.item_id)}
                      className="cursor-pointer hover:bg-slate-50"
                    >
                      <td className="px-4 py-2.5 font-medium text-slate-900">
                        <div className="flex items-center gap-2">
                          <span>{r.name}</span>
                          {r.below_reorder_level && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-800">
                              <AlertTriangle className="h-3 w-3" /> Low Stock
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-2.5 text-slate-500">{r.base_unit}</td>
                      <td className="px-4 py-2.5 text-right">{r.opening}</td>
                      <td className="px-4 py-2.5 text-right text-emerald-700">{r.receipts}</td>
                      <td className="px-4 py-2.5 text-right text-rose-700">{r.issues}</td>
                      <td className="px-4 py-2.5 text-right">{r.adjustments}</td>
                      <td className="px-4 py-2.5 text-right font-bold text-slate-900">
                        {r.closing}
                      </td>
                      <td className="px-4 py-2.5 text-right">₹{r.avg_rate}</td>
                      <td className="px-4 py-2.5 text-right font-semibold">₹{r.stock_value}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        })}

        {/* Stock Ledger Drilldown */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-bold text-slate-900">
              Append-Only Stock Ledger Movements
            </h2>
            <div className="flex flex-wrap gap-2">
              <select
                value={selectedItemId}
                onChange={(e) => setSelectedItemId(Number(e.target.value))}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              >
                {items.map((i) => (
                  <option key={i.item_id} value={i.item_id}>
                    {i.name} ({i.base_unit})
                  </option>
                ))}
              </select>
              <input
                type="date"
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="date"
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
              />
            </div>
          </div>

          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2">Date</th>
                  <th className="py-2">Source</th>
                  <th className="py-2 text-right">In</th>
                  <th className="py-2 text-right">Out</th>
                  <th className="py-2 text-right">Rate</th>
                  <th className="py-2 text-right">Avg Rate</th>
                  <th className="py-2 text-right">Balance</th>
                  <th className="py-2">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {ledger.map((row) => {
                  const href = sourceHref(row);
                  return (
                    <tr key={row.id}>
                      <td className="py-2 text-xs text-slate-500">
                        {row.tx_date.slice(0, 10)}
                      </td>
                      <td className="py-2 font-mono text-xs">
                        {href ? (
                          <Link href={href} className="font-semibold text-brand-600 hover:underline">
                            {row.source_type} #{row.source_id}
                          </Link>
                        ) : (
                          <span>
                            {row.source_type} #{row.source_id}
                          </span>
                        )}
                      </td>
                      <td className="py-2 text-right text-emerald-700">{row.qty_in}</td>
                      <td className="py-2 text-right text-rose-700">{row.qty_out}</td>
                      <td className="py-2 text-right">₹{row.rate}</td>
                      <td className="py-2 text-right">₹{row.avg_rate_after}</td>
                      <td className="py-2 text-right font-bold">{row.running_balance}</td>
                      <td className="py-2 text-xs text-slate-500">{row.notes || "-"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
