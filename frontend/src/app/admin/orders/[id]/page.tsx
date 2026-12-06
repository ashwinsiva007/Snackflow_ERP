"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiError } from "@/lib/api";
import type {
  Customer,
  Invoice,
  Item,
  Order,
  OrderStockCheckResponse,
} from "@/lib/types";

export default function AdminOrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const orderId = Number(id);

  const [order, setOrder] = useState<Order | null>(null);
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [itemsMap, setItemsMap] = useState<Record<number, Item>>({});
  const [stockCheck, setStockCheck] = useState<OrderStockCheckResponse | null>(null);
  const [linkedInvoice, setLinkedInvoice] = useState<Invoice | null>(null);
  const [editLines, setEditLines] = useState<
    { item_id: number; qty: string; unit_price: string }[]
  >([]);
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const load = useCallback(async () => {
    const [ord, chk, custs, allItems, invs] = await Promise.all([
      api.getOrder(orderId),
      api.getOrderStockCheck(orderId),
      api.getCustomers(),
      api.getItems(),
      api.getInvoices(),
    ]);
    setOrder(ord);
    setStockCheck(chk);
    setCustomer(custs.find((c) => c.id === ord.customer_id) || null);
    setItemsMap(Object.fromEntries(allItems.map((i) => [i.id, i])));
    setLinkedInvoice(invs.find((i) => i.order_id === ord.id) || null);
    setEditLines(
      ord.lines.map((l) => ({
        item_id: l.item_id,
        qty: l.qty_packets,
        unit_price: l.unit_price,
      }))
    );
  }, [orderId]);

  useEffect(() => {
    load();
  }, [load]);

  async function saveEdits() {
    if (!order) return;
    setMsg(null);
    try {
      await api.updateOrder(order.id, { lines: editLines });
      await load();
      setMsg({ type: "ok", text: "Order quantities/prices updated & audit logged." });
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Update failed" });
    }
  }

  async function handleAction(fn: () => Promise<unknown>, successMsg: string) {
    setMsg(null);
    try {
      await fn();
      await load();
      setMsg({ type: "ok", text: successMsg });
    } catch (err) {
      setMsg({ type: "err", text: err instanceof ApiError ? err.message : "Action failed" });
    }
  }

  if (!order || !stockCheck) {
    return (
      <AppShell allowedRoles={["admin"]} title="Order Detail">
        <p className="text-sm text-slate-500">Loading order...</p>
      </AppShell>
    );
  }

  const canEdit = order.status === "SUBMITTED" || order.status === "PENDING_PRODUCTION";

  return (
    <AppShell allowedRoles={["admin"]} title={`Order ${order.order_number}`}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div>
            <p className="text-xs font-mono text-slate-500">
              {order.order_number} • {order.order_date}
            </p>
            <h2 className="text-xl font-bold text-slate-900">
              {customer?.name || `Customer #${order.customer_id}`}
            </h2>
            <p className="text-xs text-slate-500">
              {customer?.state} ({customer?.state_code}) • GSTIN: {customer?.gstin || "B2C"}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <StatusBadge status={order.status} />
            {linkedInvoice && (
              <Link
                href={`/admin/invoices/${linkedInvoice.id}`}
                className="rounded-lg bg-purple-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-purple-700"
              >
                View Invoice {linkedInvoice.invoice_number}
              </Link>
            )}
          </div>
        </div>

        {/* Live Stock Sufficiency Panel */}
        <div
          className={`rounded-xl border p-5 shadow-sm ${
            stockCheck.all_sufficient
              ? "border-emerald-200 bg-emerald-50/50"
              : "border-rose-300 bg-rose-50"
          }`}
        >
          <div className="flex items-center gap-2">
            {stockCheck.all_sufficient ? (
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
            ) : (
              <AlertTriangle className="h-5 w-5 text-rose-600" />
            )}
            <h3 className="text-sm font-bold text-slate-900">
              Live Finished-Goods Stock Sufficiency Check
            </h3>
          </div>
          <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Product</th>
                  <th className="px-4 py-2.5 text-right">Required</th>
                  <th className="px-4 py-2.5 text-right">Available (Ledger)</th>
                  <th className="px-4 py-2.5 text-right">Shortage</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {stockCheck.lines.map((l) => (
                  <tr key={l.item_id}>
                    <td className="px-4 py-2.5 font-medium text-slate-900">{l.item_name}</td>
                    <td className="px-4 py-2.5 text-right">{l.required_qty}</td>
                    <td className="px-4 py-2.5 text-right">{l.available_qty}</td>
                    <td className="px-4 py-2.5 text-right font-bold text-rose-700">
                      {l.shortage_qty}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`text-xs font-bold ${
                          l.sufficient ? "text-emerald-700" : "text-rose-700"
                        }`}
                      >
                        {l.message}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Editable Order Lines */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Order Line Items</h3>
            {canEdit && (
              <button
                type="button"
                onClick={saveEdits}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
              >
                Save Edits (Audit Logged)
              </button>
            )}
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2">Product</th>
                  <th className="py-2 text-right">Qty (Packets)</th>
                  <th className="py-2 text-right">Unit Price (₹)</th>
                  <th className="py-2 text-right">Line Total (₹)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {editLines.map((ln, idx) => (
                  <tr key={ln.item_id}>
                    <td className="py-2.5 font-medium text-slate-900">
                      {itemsMap[ln.item_id]?.name || `Item #${ln.item_id}`}
                    </td>
                    <td className="py-2.5 text-right">
                      {canEdit ? (
                        <input
                          type="number"
                          step="1"
                          value={ln.qty}
                          onChange={(e) => {
                            const next = [...editLines];
                            next[idx] = { ...ln, qty: e.target.value };
                            setEditLines(next);
                          }}
                          className="w-28 rounded-lg border border-slate-300 px-2.5 py-1 text-right text-sm"
                        />
                      ) : (
                        ln.qty
                      )}
                    </td>
                    <td className="py-2.5 text-right">
                      {canEdit ? (
                        <input
                          type="number"
                          step="0.01"
                          value={ln.unit_price}
                          onChange={(e) => {
                            const next = [...editLines];
                            next[idx] = { ...ln, unit_price: e.target.value };
                            setEditLines(next);
                          }}
                          className="w-28 rounded-lg border border-slate-300 px-2.5 py-1 text-right text-sm"
                        />
                      ) : (
                        ln.unit_price
                      )}
                    </td>
                    <td className="py-2.5 text-right font-semibold text-slate-900">
                      ₹{(Number(ln.qty || 0) * Number(ln.unit_price || 0)).toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Approval / Rejection / Hold / Invoice Actions */}
        {msg && (
          <div
            className={`rounded-xl border px-4 py-3 text-sm font-medium ${
              msg.type === "ok"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border-rose-200 bg-rose-50 text-rose-800"
            }`}
          >
            {msg.text}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          {canEdit && (
            <>
              <button
                type="button"
                onClick={() =>
                  handleAction(
                    () => api.approveOrder(order.id, true),
                    "Order approved and GST Invoice generated."
                  )
                }
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                Approve &amp; Raise GST Invoice
              </button>
              <button
                type="button"
                onClick={() =>
                  handleAction(
                    () => api.approveOrder(order.id, false),
                    "Order approved."
                  )
                }
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                Approve Only
              </button>
              <button
                type="button"
                onClick={() =>
                  handleAction(
                    () =>
                      api.holdOrder(
                        order.id,
                        reason || "Pending finished goods production"
                      ),
                    "Order held as PENDING PRODUCTION."
                  )
                }
                className="rounded-lg bg-amber-500 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-600"
              >
                Hold Pending Production
              </button>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Reason for hold / reject"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="button"
                onClick={() =>
                  handleAction(
                    () => api.rejectOrder(order.id, reason || "Rejected by admin"),
                    "Order rejected."
                  )
                }
                className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
              >
                Reject
              </button>
            </>
          )}

          {order.status === "APPROVED" && !linkedInvoice && (
            <button
              type="button"
              onClick={async () => {
                try {
                  const inv = await api.raiseInvoiceForOrder(order.id);
                  router.push(`/admin/invoices/${inv.id}`);
                } catch (err) {
                  setMsg({
                    type: "err",
                    text: err instanceof ApiError ? err.message : "Failed to raise invoice",
                  });
                }
              }}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Raise GST Invoice
            </button>
          )}
        </div>
      </div>
    </AppShell>
  );
}
