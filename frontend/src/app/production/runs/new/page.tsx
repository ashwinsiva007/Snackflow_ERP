"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import { PROD_LABELS, type ProdLang } from "@/lib/i18nProd";
import type { Bom, Item, ProductionPreviewResponse, Unit } from "@/lib/types";

export default function NewProductionRunPage() {
  const router = useRouter();
  const [lang, setLang] = useState<ProdLang>("en");
  const t = PROD_LABELS[lang];

  const [finishedItems, setFinishedItems] = useState<Item[]>([]);
  const [itemsMap, setItemsMap] = useState<Record<number, Item>>({});
  const [unitsMap, setUnitsMap] = useState<Record<number, Unit>>({});
  const [units, setUnits] = useState<Unit[]>([]);
  const [boms, setBoms] = useState<Bom[]>([]);

  const [productId, setProductId] = useState<number>(0);
  const [batches, setBatches] = useState("1");
  const [actualOutput, setActualOutput] = useState("188");
  const [damagedPouches, setDamagedPouches] = useState("6");
  const [cartonsUsed, setCartonsUsed] = useState("9");
  const [rawInputs, setRawInputs] = useState<Record<number, { qty: string; unit: string }>>({});
  const [preview, setPreview] = useState<ProductionPreviewResponse | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getItems(), api.getUnits(), api.getBoms()]).then(
      ([allItems, allUnits, allBoms]) => {
        const fin = allItems.filter((i) => i.item_type === "FINISHED");
        setFinishedItems(fin);
        setItemsMap(Object.fromEntries(allItems.map((i) => [i.id, i])));
        setUnitsMap(Object.fromEntries(allUnits.map((u) => [u.id, u])));
        setUnits(allUnits);
        setBoms(allBoms);
        if (fin.length > 0) setProductId(fin[0].id);
      }
    );
  }, []);

  const selectedProduct = finishedItems.find((i) => i.id === productId) || null;
  const activeBom = useMemo(() => {
    if (!selectedProduct) return null;
    return (
      boms.find((b) => b.product_family === selectedProduct.product_family) ||
      boms.find((b) => b.product_id === selectedProduct.id) ||
      null
    );
  }, [boms, selectedProduct]);

  const rawBomLines = useMemo(() => {
    if (!activeBom) return [];
    return activeBom.lines.filter((ln) => {
      const it = itemsMap[ln.item_id];
      return it && it.item_type === "RAW";
    });
  }, [activeBom, itemsMap]);

  useEffect(() => {
    if (!activeBom) return;
    const bNum = Number(batches || 1);
    const next: Record<number, { qty: string; unit: string }> = {};
    for (const ln of rawBomLines) {
      const uCode = unitsMap[ln.unit_id]?.code || "kg";
      next[ln.item_id] = {
        qty: String(Number(ln.qty) * bNum),
        unit: uCode,
      };
    }
    setRawInputs(next);
  }, [activeBom, rawBomLines, batches, unitsMap]);

  function buildPayload() {
    return {
      product_id: productId,
      batches,
      inputs: rawBomLines.map((ln) => ({
        item_id: ln.item_id,
        qty: rawInputs[ln.item_id]?.qty || "0",
        unit: rawInputs[ln.item_id]?.unit,
      })),
      actual_output: actualOutput,
      damaged_pouches: damagedPouches,
      cartons_used: cartonsUsed,
    };
  }

  async function handlePreview() {
    setErrMsg(null);
    try {
      const res = await api.previewProductionRun(buildPayload());
      setPreview(res);
    } catch (err) {
      setErrMsg(err instanceof ApiError ? err.message : "Preview failed");
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrMsg(null);
    try {
      const created = await api.createProductionRun(buildPayload());
      router.push(`/production/runs/${created.id}`);
    } catch (err) {
      setErrMsg(err instanceof ApiError ? err.message : "Submission failed");
    }
  }

  return (
    <AppShell allowedRoles={["production", "admin"]} title={t.logRunTitle}>
      <div className="mx-auto max-w-4xl space-y-5">
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setLang(lang === "en" ? "ta" : "en")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-700"
          >
            {lang === "en" ? "தமிழ்" : "English"}
          </button>
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="grid gap-4 md:grid-cols-5">
            <div className="md:col-span-2">
              <label className="text-xs font-semibold text-slate-600">{t.product}</label>
              <select
                value={productId}
                onChange={(e) => setProductId(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {finishedItems.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">{t.batches}</label>
              <input
                type="number"
                step="0.5"
                required
                value={batches}
                onChange={(e) => setBatches(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">{t.actualOutput}</label>
              <input
                type="number"
                step="1"
                required
                value={actualOutput}
                onChange={(e) => setActualOutput(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-xs font-semibold text-slate-600">
                  {t.damagedPouches}
                </label>
                <input
                  type="number"
                  step="1"
                  required
                  value={damagedPouches}
                  onChange={(e) => setDamagedPouches(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-600">
                  {t.cartonsUsed}
                </label>
                <input
                  type="number"
                  step="1"
                  required
                  value={cartonsUsed}
                  onChange={(e) => setCartonsUsed(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                />
              </div>
            </div>
          </div>

          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
              {t.rawInputs}
            </h3>
            <div className="mt-2 grid gap-3 md:grid-cols-3">
              {rawBomLines.map((ln) => {
                const it = itemsMap[ln.item_id];
                const bomUnit = unitsMap[ln.unit_id]?.code || "kg";
                const planned = Number(ln.qty) * Number(batches || 1);
                const cur = rawInputs[ln.item_id] || { qty: String(planned), unit: bomUnit };
                return (
                  <div
                    key={ln.id}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-3"
                  >
                    <p className="text-sm font-bold text-slate-900">{it?.name}</p>
                    <p className="text-xs text-slate-500">
                      {t.planned}: {planned} {bomUnit}
                    </p>
                    <div className="mt-2 flex gap-2">
                      <input
                        type="number"
                        step="0.001"
                        required
                        value={cur.qty}
                        onChange={(e) =>
                          setRawInputs((prev) => ({
                            ...prev,
                            [ln.item_id]: { ...cur, qty: e.target.value },
                          }))
                        }
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                      />
                      <select
                        value={cur.unit}
                        onChange={(e) =>
                          setRawInputs((prev) => ({
                            ...prev,
                            [ln.item_id]: { ...cur, unit: e.target.value },
                          }))
                        }
                        className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
                      >
                        {units.map((u) => (
                          <option key={u.id} value={u.code}>
                            {u.code}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {errMsg && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {errMsg}
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={handlePreview}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              {t.previewBtn}
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
            >
              {t.submitRunBtn}
            </button>
          </div>
        </form>

        {/* Pre-save Variance Preview */}
        {preview && (
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-slate-900">
                Pre-Save Variance Preview (Tolerance &gt; {preview.tolerance_percent}%)
              </h3>
              <div className="flex items-center gap-2 text-xs font-bold">
                <span>
                  Yield: {preview.actual_output} / {preview.expected_output} (
                  {preview.yield_variance_pct}%)
                </span>
                {preview.yield_flagged ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-rose-700">
                    <AlertTriangle className="h-3.5 w-3.5" /> {t.flagged}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" /> {t.ok}
                  </span>
                )}
              </div>
            </div>

            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2">{t.item}</th>
                    <th className="py-2 text-right">{t.planned}</th>
                    <th className="py-2 text-right">{t.actual}</th>
                    <th className="py-2 text-right">{t.variance}</th>
                    <th className="py-2 text-right">{t.status}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {preview.lines.map((l) => (
                    <tr key={l.item_id}>
                      <td className="py-2 font-medium text-slate-900">{l.item_name}</td>
                      <td className="py-2 text-right">
                        {l.planned_qty} {l.unit_code}
                      </td>
                      <td className="py-2 text-right">
                        {l.actual_qty} {l.unit_code}
                      </td>
                      <td className="py-2 text-right font-semibold">{l.variance_pct}%</td>
                      <td className="py-2 text-right">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                            l.flagged
                              ? "bg-rose-100 text-rose-700"
                              : "bg-emerald-50 text-emerald-700"
                          }`}
                        >
                          {l.flagged ? t.flagged : t.ok}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
