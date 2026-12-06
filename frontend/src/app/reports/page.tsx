"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, downloadProtectedFile } from "@/lib/api";

const REPORT_LIST = [
  { slug: "sales-register", label: "Sales Register", dated: true },
  { slug: "sales-by-customer", label: "Sales by Customer", dated: true },
  { slug: "sales-by-product", label: "Sales by Product", dated: true },
  { slug: "gst-gstr1", label: "GST GSTR-1 (Outward)", dated: true },
  { slug: "gst-gstr3b", label: "GST GSTR-3B Summary", dated: true },
  { slug: "purchase-register", label: "Purchase Register", dated: true },
  { slug: "stock-summary", label: "Stock Summary", dated: false },
  { slug: "stock-ledger", label: "Stock Ledger", dated: true },
  { slug: "production", label: "Production & Variance", dated: true },
  { slug: "payments", label: "Payments & Collections", dated: true },
  { slug: "outstanding-ageing", label: "Outstanding & Ageing", dated: false },
  { slug: "product-margins", label: "Cost & Product Margins", dated: true },
];

export default function ReportsHubPage() {
  const [slug, setSlug] = useState("sales-register");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);

  const activeMeta = REPORT_LIST.find((r) => r.slug === slug) || REPORT_LIST[0];

  const loadReport = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (activeMeta.dated && fromDate) params.from = fromDate;
      if (activeMeta.dated && toDate) params.to = toDate;
      const data = await api.getReport(slug, params);
      setRows((data.rows as Record<string, unknown>[]) || []);
    } finally {
      setLoading(false);
    }
  }, [slug, fromDate, toDate, activeMeta.dated]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  function exportFile(fmt: "csv" | "xlsx" | "pdf") {
    const params = new URLSearchParams({ format: fmt });
    if (activeMeta.dated && fromDate) params.set("from", fromDate);
    if (activeMeta.dated && toDate) params.set("to", toDate);
    downloadProtectedFile(
      `/reports/${slug}?${params.toString()}`,
      `${slug}.${fmt}`
    );
  }

  const columns = rows.length > 0 ? Object.keys(rows[0]) : [];

  return (
    <AppShell
      allowedRoles={["accountant", "owner", "admin"]}
      title="Reports & GST Hub"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {REPORT_LIST.map((r) => (
            <button
              key={r.slug}
              type="button"
              onClick={() => setSlug(r.slug)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                slug === r.slug
                  ? "bg-brand-600 text-white"
                  : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex flex-wrap items-center gap-2">
            {activeMeta.dated && (
              <>
                <label className="text-xs font-semibold text-slate-600">From:</label>
                <input
                  type="date"
                  value={fromDate}
                  onChange={(e) => setFromDate(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <label className="text-xs font-semibold text-slate-600">To:</label>
                <input
                  type="date"
                  value={toDate}
                  onChange={(e) => setToDate(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </>
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            {(["csv", "xlsx", "pdf"] as const).map((fmt) => (
              <button
                key={fmt}
                type="button"
                onClick={() => exportFile(fmt)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold uppercase text-slate-800 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                Export {fmt}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          {loading ? (
            <p className="p-6 text-sm text-slate-500">Loading {activeMeta.label}...</p>
          ) : rows.length === 0 ? (
            <p className="p-8 text-center text-sm text-slate-500">
              No records found for this report and date range.
            </p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  {columns.map((col) => (
                    <th key={col} className="px-4 py-3">
                      {col.replace(/_/g, " ")}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-50">
                    {columns.map((col) => (
                      <td key={col} className="px-4 py-2.5 text-slate-800">
                        {String(row[col] ?? "-")}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </AppShell>
  );
}
