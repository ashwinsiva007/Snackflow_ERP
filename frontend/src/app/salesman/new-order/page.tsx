"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Check, Minus, Plus, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import {
  cacheCatalog,
  queueOfflineOrder,
  readCachedCatalog,
  syncPendingOfflineOrders,
} from "@/lib/offlineDb";
import type { Customer, Item, PriceListEntry, Unit } from "@/lib/types";

function resolvePrice(
  item: Item,
  customerId: number | null,
  priceList: PriceListEntry[]
): number {
  if (customerId !== null) {
    const override = priceList.find(
      (p) => p.is_active && p.item_id === item.id && p.customer_id === customerId
    );
    if (override) return Number(override.price);
  }
  const def = priceList.find(
    (p) => p.is_active && p.item_id === item.id && p.customer_id === null
  );
  if (def) return Number(def.price);
  return item.selling_price ? Number(item.selling_price) : 0;
}

export default function SalesmanNewOrderPage() {
  const router = useRouter();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [items, setItems] = useState<Item[]>([]);
  const [priceList, setPriceList] = useState<PriceListEntry[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);
  const [search, setSearch] = useState("");
  const [selectedCustomerId, setSelectedCustomerId] = useState<number | null>(null);
  const [qtyMap, setQtyMap] = useState<Record<number, number>>({});
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "warn" | "err"; msg: string } | null>(null);

  useEffect(() => {
    async function load() {
      try {
        await syncPendingOfflineOrders();
        const [custs, allItems, pl, u] = await Promise.all([
          api.getCustomers(),
          api.getItems(),
          api.getPriceList(),
          api.getUnits(),
        ]);
        const finished = allItems.filter((i) => i.item_type === "FINISHED" && i.is_active);
        setCustomers(custs);
        setItems(finished);
        setPriceList(pl);
        setUnits(u);
        if (custs.length === 1) setSelectedCustomerId(custs[0].id);
        await cacheCatalog({ customers: custs, items: finished, priceList: pl, units: u });
      } catch {
        const [cCust, cItems, cPl, cUnits] = await Promise.all([
          readCachedCatalog<Customer[]>("customers"),
          readCachedCatalog<Item[]>("items"),
          readCachedCatalog<PriceListEntry[]>("priceList"),
          readCachedCatalog<Unit[]>("units"),
        ]);
        if (cCust) {
          setCustomers(cCust);
          if (cCust.length === 1) setSelectedCustomerId(cCust[0].id);
        }
        if (cItems) setItems(cItems);
        if (cPl) setPriceList(cPl);
        if (cUnits) setUnits(cUnits);
      }
    }
    load();
  }, []);

  const filteredCustomers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return customers;
    return customers.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.state.toLowerCase().includes(q)
    );
  }, [customers, search]);

  const selectedCustomer = customers.find((c) => c.id === selectedCustomerId) || null;

  const lineEntries = useMemo(() => {
    return items
      .map((item) => {
        const qty = qtyMap[item.id] || 0;
        const price = resolvePrice(item, selectedCustomerId, priceList);
        return {
          item,
          qty,
          price,
          subtotal: qty * price,
        };
      })
      .filter((x) => x.qty > 0);
  }, [items, qtyMap, selectedCustomerId, priceList]);

  const runningTotal = lineEntries.reduce((acc, x) => acc + x.subtotal, 0);

  function setItemQty(itemId: number, nextQty: number) {
    setQtyMap((prev) => ({ ...prev, [itemId]: Math.max(0, nextQty) }));
  }

  async function handleSubmit() {
    if (!selectedCustomer) {
      setFeedback({ type: "err", msg: "Please select a customer first." });
      return;
    }
    if (lineEntries.length === 0) {
      setFeedback({ type: "err", msg: "Add at least one product quantity." });
      return;
    }

    setSubmitting(true);
    setFeedback(null);
    const clientUuid =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `ord-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const today = new Date().toISOString().slice(0, 10);

    const payloadLines = lineEntries.map((entry) => {
      const unitObj = units.find((u) => u.id === entry.item.base_unit_id);
      return {
        item_id: entry.item.id,
        item_name: entry.item.name,
        qty: String(entry.qty),
        unit: unitObj?.code || "packet",
        unit_price: entry.price.toFixed(2),
      };
    });

    if (typeof navigator !== "undefined" && !navigator.onLine) {
      await queueOfflineOrder({
        client_uuid: clientUuid,
        customer_id: selectedCustomer.id,
        customer_name: selectedCustomer.name,
        order_date: today,
        notes: notes || undefined,
        total_amount: runningTotal.toFixed(2),
        created_at: new Date().toISOString(),
        lines: payloadLines,
      });
      setQtyMap({});
      setNotes("");
      setSubmitting(false);
      setFeedback({
        type: "warn",
        msg: "Offline: Order saved locally with Pending Sync badge.",
      });
      return;
    }

    try {
      const created = await api.createOrder({
        customer_id: selectedCustomer.id,
        client_uuid: clientUuid,
        order_date: today,
        notes: notes || undefined,
        lines: payloadLines.map((l) => ({
          item_id: l.item_id,
          qty: l.qty,
          unit: l.unit,
        })),
      });
      setQtyMap({});
      setNotes("");
      setFeedback({
        type: "ok",
        msg: `Order ${created.order_number} submitted!`,
      });
      setTimeout(() => router.push("/salesman/orders"), 600);
    } catch (err) {
      if (err instanceof ApiError) {
        setFeedback({ type: "err", msg: err.message });
      } else {
        await queueOfflineOrder({
          client_uuid: clientUuid,
          customer_id: selectedCustomer.id,
          customer_name: selectedCustomer.name,
          order_date: today,
          notes: notes || undefined,
          total_amount: runningTotal.toFixed(2),
          created_at: new Date().toISOString(),
          lines: payloadLines,
        });
        setQtyMap({});
        setFeedback({
          type: "warn",
          msg: "Connection lost: Order queued offline for automatic sync.",
        });
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell allowedRoles={["salesman"]} title="New Order">
      <div className="space-y-4">
        {/* Step 1: Searchable Customer Picker */}
        <section className="rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm">
          <label className="text-xs font-bold uppercase tracking-wider text-slate-500">
            1. Pick Customer
          </label>
          <div className="relative mt-2">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search customer..."
              className="h-10 w-full rounded-xl border border-slate-300 pl-9 pr-3 text-sm focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div className="mt-2.5 grid gap-2">
            {filteredCustomers.map((c) => {
              const selected = c.id === selectedCustomerId;
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setSelectedCustomerId(c.id)}
                  className={`flex min-h-[48px] items-center justify-between rounded-xl border px-3.5 py-2.5 text-left transition ${
                    selected
                      ? "border-brand-500 bg-brand-50 ring-2 ring-brand-200"
                      : "border-slate-200 bg-white hover:bg-slate-50"
                  }`}
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{c.name}</p>
                    <p className="text-xs text-slate-500">
                      {c.customer_type} • {c.state}
                    </p>
                  </div>
                  {selected && <Check className="h-5 w-5 text-brand-600" />}
                </button>
              );
            })}
            {filteredCustomers.length === 0 && (
              <p className="py-2 text-center text-xs text-slate-500">No customers found.</p>
            )}
          </div>
        </section>

        {/* Step 2: Tap Products & Steppers */}
        <section className="rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
            2. Tap Products & Quantities
          </p>
          <div className="mt-2.5 space-y-3">
            {items.map((item) => {
              const qty = qtyMap[item.id] || 0;
              const price = resolvePrice(item, selectedCustomerId, priceList);
              return (
                <div
                  key={item.id}
                  className={`rounded-xl border p-3 transition ${
                    qty > 0 ? "border-brand-400 bg-brand-50/30" : "border-slate-200"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold text-slate-900">{item.name}</p>
                      <p className="text-xs text-slate-500">
                        ₹{price.toFixed(2)} / packet • GST {item.gst_percent}%
                      </p>
                    </div>
                    <p className="text-sm font-bold text-slate-900">
                      ₹{(qty * price).toFixed(2)}
                    </p>
                  </div>

                  <div className="mt-3 flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        aria-label={`Decrease ${item.name}`}
                        onClick={() => setItemQty(item.id, qty - 1)}
                        className="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-300 bg-white text-slate-700 active:scale-95"
                      >
                        <Minus className="h-5 w-5" />
                      </button>
                      <input
                        type="number"
                        min={0}
                        aria-label={`Quantity for ${item.name}`}
                        value={qty || ""}
                        placeholder="0"
                        onChange={(e) =>
                          setItemQty(item.id, Math.max(0, Number(e.target.value) || 0))
                        }
                        className="h-11 w-20 rounded-xl border border-slate-300 text-center text-base font-bold focus:border-brand-500 focus:outline-none"
                      />
                      <button
                        type="button"
                        aria-label={`Increase ${item.name}`}
                        onClick={() => setItemQty(item.id, qty + 1)}
                        className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-600 text-white active:scale-95"
                      >
                        <Plus className="h-5 w-5" />
                      </button>
                    </div>

                    <div className="flex gap-1">
                      {[10, 50].map((inc) => (
                        <button
                          key={inc}
                          type="button"
                          onClick={() => setItemQty(item.id, qty + inc)}
                          className="h-11 rounded-xl border border-slate-200 bg-slate-50 px-2.5 text-xs font-semibold text-slate-700 active:bg-slate-200"
                        >
                          +{inc}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Notes & Running Total */}
        <section className="rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm">
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Delivery note (optional)"
            className="h-10 w-full rounded-xl border border-slate-300 px-3 text-sm focus:border-brand-500 focus:outline-none"
          />

          <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-3">
            <div>
              <p className="text-xs text-slate-500">
                {lineEntries.reduce((a, b) => a + b.qty, 0)} packets
              </p>
              <p className="text-lg font-extrabold text-slate-900">
                ₹{runningTotal.toFixed(2)}
              </p>
            </div>
            <button
              type="button"
              disabled={submitting}
              onClick={handleSubmit}
              className="h-12 rounded-xl bg-brand-600 px-6 text-sm font-bold text-white shadow-sm active:scale-95 disabled:opacity-60"
            >
              {submitting ? "Submitting..." : "Submit Order"}
            </button>
          </div>

          {feedback && (
            <div
              className={`mt-3 rounded-xl px-3 py-2 text-xs font-semibold ${
                feedback.type === "ok"
                  ? "bg-emerald-50 text-emerald-800"
                  : feedback.type === "warn"
                  ? "bg-amber-50 text-amber-800"
                  : "bg-rose-50 text-rose-800"
              }`}
            >
              {feedback.msg}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
