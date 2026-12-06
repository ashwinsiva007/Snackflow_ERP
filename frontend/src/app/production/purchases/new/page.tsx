"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import { PROD_LABELS, type ProdLang } from "@/lib/i18nProd";
import type { Item, Supplier, Unit } from "@/lib/types";

export default function NewPurchasePage() {
  const router = useRouter();
  const [lang, setLang] = useState<ProdLang>("en");
  const t = PROD_LABELS[lang];

  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [items, setItems] = useState<Item[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);

  const [supplierId, setSupplierId] = useState<number>(0);
  const [invoiceRef, setInvoiceRef] = useState("");
  const [itemId, setItemId] = useState<number>(0);
  const [qty, setQty] = useState("60");
  const [unitCode, setUnitCode] = useState("kg");
  const [rate, setRate] = useState("45.00");
  const [msg, setMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    Promise.all([api.getSuppliers(), api.getItems(), api.getUnits()]).then(
      ([sups, allItems, u]) => {
        const purchasable = allItems.filter((i) => i.item_type !== "FINISHED");
        setSuppliers(sups);
        setItems(purchasable);
        setUnits(u);
        if (sups.length > 0) setSupplierId(sups[0].id);
        if (purchasable.length > 0) {
          setItemId(purchasable[0].id);
          const baseU = u.find((x) => x.id === purchasable[0].base_unit_id);
          if (baseU) setUnitCode(baseU.code);
        }
      }
    );
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      const pur = await api.createPurchase({
        supplier_id: supplierId,
        invoice_ref: invoiceRef || undefined,
        lines: [{ item_id: itemId, qty, unit: unitCode, rate }],
      });
      setMsg({ type: "ok", text: `Purchase ${pur.purchase_number} posted to stock ledger!` });
      setTimeout(() => router.push("/inventory"), 700);
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Failed" });
    }
  }

  return (
    <AppShell allowedRoles={["production", "admin"]} title={t.recordPurchaseTitle}>
      <div className="mx-auto max-w-2xl space-y-4">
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
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="text-xs font-semibold text-slate-600">{t.supplier}</label>
              <select
                value={supplierId}
                onChange={(e) => setSupplierId(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">{t.invoiceRef}</label>
              <input
                type="text"
                value={invoiceRef}
                onChange={(e) => setInvoiceRef(e.target.value)}
                placeholder="BILL-001"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-4">
            <div className="md:col-span-2">
              <label className="text-xs font-semibold text-slate-600">{t.item}</label>
              <select
                value={itemId}
                onChange={(e) => {
                  const nextId = Number(e.target.value);
                  setItemId(nextId);
                  const it = items.find((x) => x.id === nextId);
                  const baseU = it ? units.find((u) => u.id === it.base_unit_id) : null;
                  if (baseU) setUnitCode(baseU.code);
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {items.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.name} ({i.item_type})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">{t.qty}</label>
              <input
                type="number"
                step="0.001"
                required
                value={qty}
                onChange={(e) => setQty(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">{t.unit}</label>
              <select
                value={unitCode}
                onChange={(e) => setUnitCode(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {units.map((u) => (
                  <option key={u.id} value={u.code}>
                    {u.code}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="text-xs font-semibold text-slate-600">{t.rate}</label>
              <input
                type="number"
                step="0.0001"
                required
                value={rate}
                onChange={(e) => setRate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex items-end justify-end">
              <div className="text-right">
                <p className="text-xs text-slate-500">Line Total</p>
                <p className="text-xl font-extrabold text-slate-900">
                  ₹{(Number(qty || 0) * Number(rate || 0)).toFixed(2)}
                </p>
              </div>
            </div>
          </div>

          {msg && (
            <div
              className={`rounded-lg px-3 py-2 text-sm font-medium ${
                msg.type === "ok"
                  ? "bg-emerald-50 text-emerald-800"
                  : "bg-rose-50 text-rose-800"
              }`}
            >
              {msg.text}
            </div>
          )}

          <button
            type="submit"
            className="rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
          >
            {t.submitPurchaseBtn}
          </button>
        </form>
      </div>
    </AppShell>
  );
}
