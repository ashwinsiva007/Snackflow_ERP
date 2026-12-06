"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { PROD_LABELS, type ProdLang } from "@/lib/i18nProd";
import type { Item, ProductionRun } from "@/lib/types";

export default function ProductionRunsListPage() {
  const [lang, setLang] = useState<ProdLang>("en");
  const t = PROD_LABELS[lang];
  const [runs, setRuns] = useState<ProductionRun[]>([]);
  const [itemsMap, setItemsMap] = useState<Record<number, Item>>({});

  useEffect(() => {
    Promise.all([api.getProductionRuns(), api.getItems()]).then(([r, i]) => {
      setRuns(r);
      setItemsMap(Object.fromEntries(i.map((x) => [x.id, x])));
    });
  }, []);

  return (
    <AppShell allowedRoles={["production", "admin"]} title={t.runsTitle}>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex gap-2">
            <Link
              href="/production/runs/new"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              + {t.newRunBtn}
            </Link>
            <Link
              href="/production/purchases/new"
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              + {t.newPurchaseBtn}
            </Link>
          </div>
          <button
            type="button"
            onClick={() => setLang(lang === "en" ? "ta" : "en")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-700"
          >
            {lang === "en" ? "தமிழ்" : "English"}
          </button>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Run No</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">{t.product}</th>
                <th className="px-4 py-3 text-right">{t.batches}</th>
                <th className="px-4 py-3 text-right">{t.planned}</th>
                <th className="px-4 py-3 text-right">{t.actual}</th>
                <th className="px-4 py-3 text-right">Yield Var %</th>
                <th className="px-4 py-3">Flags</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((r) => {
                const flaggedCount = r.consumptions.filter((c) => c.flagged).length;
                return (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-semibold">{r.run_number}</td>
                    <td className="px-4 py-3 text-slate-600">{r.run_date}</td>
                    <td className="px-4 py-3 font-medium">
                      {itemsMap[r.product_id]?.name || `Product #${r.product_id}`}
                    </td>
                    <td className="px-4 py-3 text-right">{r.batches}</td>
                    <td className="px-4 py-3 text-right">{r.expected_output}</td>
                    <td className="px-4 py-3 text-right font-bold">{r.actual_output}</td>
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-bold ${
                          r.yield_flagged
                            ? "bg-rose-100 text-rose-700"
                            : "bg-emerald-50 text-emerald-700"
                        }`}
                      >
                        {r.yield_variance_pct}%
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {flaggedCount > 0 || r.yield_flagged ? (
                        <span className="font-bold text-amber-700">
                          {flaggedCount} input(s){r.yield_flagged ? " + yield" : ""}
                        </span>
                      ) : (
                        <span className="text-emerald-700">{t.ok}</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        href={`/production/runs/${r.id}`}
                        className="text-xs font-semibold text-brand-600 hover:underline"
                      >
                        Detail / Costs →
                      </Link>
                    </td>
                  </tr>
                );
              })}
              {runs.length === 0 && (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-slate-500">
                    No production runs logged yet.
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
