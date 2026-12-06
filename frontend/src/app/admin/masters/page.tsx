"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import type { Bom, Customer, Item, PriceListEntry, Unit } from "@/lib/types";

export default function AdminMastersPage() {
  const [tab, setTab] = useState<"items" | "customers" | "prices" | "boms">("items");
  const [items, setItems] = useState<Item[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [prices, setPrices] = useState<PriceListEntry[]>([]);
  const [boms, setBoms] = useState<Bom[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  // New Item form (supports adding e.g. Murukku 500 g with pack_size_factor=2.5)
  const [sku, setSku] = useState("");
  const [itemName, setItemName] = useState("");
  const [itemType, setItemType] = useState("FINISHED");
  const [baseUnitId, setBaseUnitId] = useState<number>(0);
  const [hsn, setHsn] = useState("19059090");
  const [gstPct, setGstPct] = useState("5.00");
  const [sellingPrice, setSellingPrice] = useState("120.00");
  const [family, setFamily] = useState("MURUKKU");
  const [packFactor, setPackFactor] = useState("1.000000");

  async function load() {
    const [i, c, p, b, u] = await Promise.all([
      api.getItems(),
      api.getCustomers(),
      api.getPriceList(),
      api.getBoms(),
      api.getUnits(),
    ]);
    setItems(i);
    setCustomers(c);
    setPrices(p);
    setBoms(b);
    setUnits(u);
    if (u.length > 0 && baseUnitId === 0) {
      const pkt = u.find((x) => x.code === "packet") || u[0];
      setBaseUnitId(pkt.id);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const unitMap = Object.fromEntries(units.map((u) => [u.id, u.code]));
  const itemMap = Object.fromEntries(items.map((i) => [i.id, i.name]));
  const custMap = Object.fromEntries(customers.map((c) => [c.id, c.name]));

  async function handleCreateItem(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createItem({
        sku,
        name: itemName,
        item_type: itemType,
        base_unit_id: baseUnitId,
        hsn_code: hsn || null,
        gst_percent: gstPct,
        selling_price: itemType === "FINISHED" ? sellingPrice : null,
        product_family: family || null,
        pack_size_factor: packFactor,
      });
      setSku("");
      setItemName("");
      setMsg("Item created.");
      await load();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.message : "Failed to create item");
    }
  }

  return (
    <AppShell allowedRoles={["admin"]} title="Master Data">
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {(["items", "customers", "prices", "boms"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-lg px-4 py-2 text-xs font-bold uppercase tracking-wider ${
                tab === t
                  ? "bg-slate-900 text-white"
                  : "border border-slate-200 bg-white text-slate-700"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {tab === "items" && (
          <div className="space-y-4">
            <form
              onSubmit={handleCreateItem}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
            >
              <h3 className="text-sm font-bold text-slate-900">
                Add Item (supports Family BOM + Pack-Size Factor)
              </h3>
              <div className="mt-3 grid gap-3 md:grid-cols-4">
                <input
                  required
                  value={sku}
                  onChange={(e) => setSku(e.target.value)}
                  placeholder="SKU (e.g. FIN-MURUKKU-500G)"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  required
                  value={itemName}
                  onChange={(e) => setItemName(e.target.value)}
                  placeholder="Name (e.g. Murukku 500 g)"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <select
                  value={itemType}
                  onChange={(e) => setItemType(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="FINISHED">FINISHED</option>
                  <option value="RAW">RAW</option>
                  <option value="PACKAGING">PACKAGING</option>
                </select>
                <select
                  value={baseUnitId}
                  onChange={(e) => setBaseUnitId(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  {units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.code} ({u.name})
                    </option>
                  ))}
                </select>
                <input
                  value={hsn}
                  onChange={(e) => setHsn(e.target.value)}
                  placeholder="HSN"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  value={gstPct}
                  onChange={(e) => setGstPct(e.target.value)}
                  placeholder="GST %"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  value={sellingPrice}
                  onChange={(e) => setSellingPrice(e.target.value)}
                  placeholder="Selling Price"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <div className="flex gap-2">
                  <input
                    value={family}
                    onChange={(e) => setFamily(e.target.value)}
                    placeholder="Family"
                    className="w-1/2 rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                  <input
                    value={packFactor}
                    onChange={(e) => setPackFactor(e.target.value)}
                    placeholder="Pack Factor"
                    className="w-1/2 rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                  />
                </div>
              </div>
              <div className="mt-3 flex items-center gap-3">
                <button
                  type="submit"
                  className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-bold text-white"
                >
                  Create Item
                </button>
                {msg && <span className="text-xs font-semibold text-slate-700">{msg}</span>}
              </div>
            </form>

            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">SKU</th>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Unit</th>
                    <th className="px-4 py-3">HSN</th>
                    <th className="px-4 py-3 text-right">GST%</th>
                    <th className="px-4 py-3 text-right">Reorder</th>
                    <th className="px-4 py-3 text-right">Price</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((i) => (
                    <tr key={i.id}>
                      <td className="px-4 py-2.5 font-mono text-xs">{i.sku}</td>
                      <td className="px-4 py-2.5 font-medium">{i.name}</td>
                      <td className="px-4 py-2.5 text-xs">{i.item_type}</td>
                      <td className="px-4 py-2.5">{unitMap[i.base_unit_id]}</td>
                      <td className="px-4 py-2.5 font-mono text-xs">{i.hsn_code || "-"}</td>
                      <td className="px-4 py-2.5 text-right">{i.gst_percent}%</td>
                      <td className="px-4 py-2.5 text-right">{i.reorder_level}</td>
                      <td className="px-4 py-2.5 text-right">
                        {i.selling_price ? `₹${i.selling_price}` : "-"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "customers" && (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">State</th>
                  <th className="px-4 py-3">GSTIN</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {customers.map((c) => (
                  <tr key={c.id}>
                    <td className="px-4 py-2.5 font-semibold">{c.name}</td>
                    <td className="px-4 py-2.5 text-xs">{c.customer_type}</td>
                    <td className="px-4 py-2.5">
                      {c.state} ({c.state_code})
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs">{c.gstin || "Unregistered"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "prices" && (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Item</th>
                  <th className="px-4 py-3">Customer Override</th>
                  <th className="px-4 py-3 text-right">Price</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {prices.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-2.5 font-medium">{itemMap[p.item_id]}</td>
                    <td className="px-4 py-2.5">
                      {p.customer_id ? custMap[p.customer_id] : "Default (All Customers)"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-bold">₹{p.price}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "boms" && (
          <div className="space-y-4">
            {boms.map((b) => (
              <div
                key={b.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-base font-bold text-slate-900">
                    {b.name} (Family: {b.product_family})
                  </h3>
                  <span className="text-xs font-semibold text-slate-600">
                    1 batch = {b.batch_yield_packets} packets
                  </span>
                </div>
                <div className="mt-3 grid gap-2 md:grid-cols-3">
                  {b.lines.map((ln) => (
                    <div
                      key={ln.id}
                      className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                    >
                      <span className="font-semibold text-slate-800">{itemMap[ln.item_id]}</span>
                      <span>
                        {ln.qty} {unitMap[ln.unit_id]} ({ln.basis})
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
