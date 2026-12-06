"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import { PROD_LABELS, type ProdLang } from "@/lib/i18nProd";
import type { Item, ProductionCostSummary, ProductionRun } from "@/lib/types";

export default function ProductionRunDetailPage() {
  const { id } = useParams<{ id: string }>();
  const runId = Number(id);
  const [lang, setLang] = useState<ProdLang>("en");
  const t = PROD_LABELS[lang];

  const [run, setRun] = useState<ProductionRun | null>(null);
  const [summary, setSummary] = useState<ProductionCostSummary | null>(null);
  const [itemsMap, setItemsMap] = useState<Record<number, Item>>({});
  const [costType, setCostType] = useState("LABOUR");
  const [amount, setAmount] = useState("");
  const [desc, setDesc] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [r, s, items] = await Promise.all([
      api.getProductionRun(runId),
      api.getProductionCostSummary(runId),
      api.getItems(),
    ]);
    setRun(r);
    setSummary(s);
    setItemsMap(Object.fromEntries(items.map((i) => [i.id, i])));
  }, [runId]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleAddCost(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      await api.addProductionCost(runId, {
        cost_type: costType,
        amount,
        description: desc || undefined,
      });
      setAmount("");
      setDesc("");
      await load();
      setMsg("Cost entry added.");
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to add cost");
    }
  }

  if (!run || !summary) {
    return (
      <AppShell allowedRoles={["production", "admin", "accountant", "owner"]} title={t.runDetailTitle}>
        <p className="text-sm text-slate-500">Loading run...</p>
      </AppShell>
    );
  }

  return (
    <AppShell
      allowedRoles={["production", "admin", "accountant", "owner"]}
      title={`${run.run_number} — ${itemsMap[run.product_id]?.name || ""}`}
    >
      <div className="space-y-6">
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setLang(lang === "en" ? "ta" : "en")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-700"
          >
            {lang === "en" ? "தமிழ்" : "English"}
          </button>
        </div>

        {/* KPI Cards */}
        <div className="grid gap-4 md:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs text-slate-500">Expected vs Good Output</p>
            <p className="mt-1 text-xl font-extrabold text-slate-900">
              {run.actual_output} / {run.expected_output}
            </p>
            <p
              className={`mt-1 text-xs font-bold ${
                run.yield_flagged ? "text-rose-700" : "text-emerald-700"
              }`}
            >
              Yield Variance: {run.yield_variance_pct}% {run.yield_flagged ? "(FLAGGED)" : ""}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs text-slate-500">
              {t.rawCost} + {t.pkgCost}
            </p>
            <p className="mt-1 text-xl font-extrabold text-slate-900">
              ₹{(Number(summary.raw_material_cost) + Number(summary.packaging_cost)).toFixed(2)}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Raw ₹{summary.raw_material_cost} • Pkg ₹{summary.packaging_cost}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs text-slate-500">{t.overheadCost}</p>
            <p className="mt-1 text-xl font-extrabold text-slate-900">
              ₹{summary.overhead_cost}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Labour ₹{summary.labour_cost} • Gas ₹{summary.gas_power_cost}
            </p>
          </div>
          <div className="rounded-xl border border-brand-200 bg-brand-50 p-4 shadow-sm">
            <p className="text-xs font-semibold text-brand-700">{t.costPerPacket}</p>
            <p className="mt-1 text-2xl font-extrabold text-brand-900">
              ₹{summary.cost_per_good_packet}
            </p>
            <p className="mt-1 text-xs text-brand-700">
              {t.totalCost}: ₹{summary.total_cost}
            </p>
          </div>
        </div>

        {/* Planned vs Actual Table */}
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Planned vs Actual Consumption</h3>
          <table className="mt-3 w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2">{t.item}</th>
                <th className="py-2 text-right">{t.planned}</th>
                <th className="py-2 text-right">{t.actual}</th>
                <th className="py-2 text-right">{t.variance}</th>
                <th className="py-2 text-right">Weighted Avg Rate</th>
                <th className="py-2 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {run.consumptions.map((c) => (
                <tr key={c.id}>
                  <td className="py-2.5 font-medium text-slate-900">
                    {itemsMap[c.item_id]?.name || `Item #${c.item_id}`}
                  </td>
                  <td className="py-2.5 text-right">{c.planned_qty}</td>
                  <td className="py-2.5 text-right font-semibold">{c.actual_qty}</td>
                  <td className="py-2.5 text-right font-semibold">{c.variance_pct}%</td>
                  <td className="py-2.5 text-right">₹{c.unit_cost}</td>
                  <td className="py-2.5 text-right">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                        c.flagged
                          ? "bg-rose-100 text-rose-700"
                          : "bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {c.flagged ? t.flagged : t.ok}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Add Overhead Cost */}
        <form
          onSubmit={handleAddCost}
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <h3 className="text-sm font-bold text-slate-900">{t.addCostTitle}</h3>
          <div className="mt-3 grid gap-3 md:grid-cols-4">
            <select
              value={costType}
              onChange={(e) => setCostType(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="LABOUR">LABOUR</option>
              <option value="GAS_POWER">GAS_POWER</option>
              <option value="OTHER">OTHER</option>
            </select>
            <input
              type="number"
              step="0.01"
              required
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder={t.amount}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              placeholder="Description (optional)"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              {t.addCostBtn}
            </button>
          </div>
          {msg && <p className="mt-2 text-xs font-semibold text-emerald-700">{msg}</p>}
        </form>
      </div>
    </AppShell>
  );
}
