"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Download, Mail, MessageCircle, Truck, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiError, downloadProtectedFile } from "@/lib/api";
import type { Invoice, InvoiceShareLinks } from "@/lib/types";

export default function AdminInvoiceDetailPage() {
  const { id } = useParams<{ id: string }>();
  const invoiceId = Number(id);
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [share, setShare] = useState<InvoiceShareLinks | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [msg, setMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const load = useCallback(async () => {
    const [inv, links] = await Promise.all([
      api.getInvoice(invoiceId),
      api.getInvoiceShareLinks(invoiceId),
    ]);
    setInvoice(inv);
    setShare(links);
  }, [invoiceId]);

  useEffect(() => {
    load();
  }, [load]);

  if (!invoice) {
    return (
      <AppShell allowedRoles={["admin"]} title="Invoice Detail">
        <p className="text-sm text-slate-500">Loading invoice...</p>
      </AppShell>
    );
  }

  return (
    <AppShell allowedRoles={["admin"]} title={`Invoice ${invoice.invoice_number}`}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div>
            <p className="text-xs font-mono uppercase text-slate-500">
              FY {invoice.financial_year} • {invoice.invoice_date}
            </p>
            <h2 className="mt-1 text-2xl font-bold text-slate-900">
              {invoice.invoice_number}
            </h2>
            <p className="mt-1 text-sm text-slate-700">
              Bill To: <span className="font-semibold">{invoice.customer_name}</span> (GSTIN:{" "}
              {invoice.customer_gstin || "B2C"})
            </p>
            <p className="text-xs text-slate-500">
              Place of Supply: {invoice.place_of_supply} • {invoice.supply_type}
            </p>
          </div>
          <div className="flex flex-col items-end gap-3">
            <StatusBadge status={invoice.status} />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() =>
                  downloadProtectedFile(
                    `/invoices/${invoice.id}/pdf`,
                    `invoice_${invoice.invoice_number.replace(/\//g, "_")}.pdf`
                  )
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
              >
                <Download className="h-4 w-4" />
                Download PDF
              </button>
              {share && (
                <>
                  <a
                    href={share.whatsapp_link}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    <MessageCircle className="h-4 w-4" />
                    WhatsApp
                  </a>
                  <a
                    href={share.mailto_link}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3 py-2 text-xs font-semibold text-white hover:bg-sky-700"
                  >
                    <Mail className="h-4 w-4" />
                    Email
                  </a>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Item</th>
                <th className="px-4 py-3">HSN</th>
                <th className="px-4 py-3 text-right">Qty</th>
                <th className="px-4 py-3 text-right">Rate</th>
                <th className="px-4 py-3 text-right">Taxable</th>
                <th className="px-4 py-3 text-right">GST %</th>
                <th className="px-4 py-3 text-right">CGST</th>
                <th className="px-4 py-3 text-right">SGST</th>
                <th className="px-4 py-3 text-right">IGST</th>
                <th className="px-4 py-3 text-right">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {invoice.lines.map((ln) => (
                <tr key={ln.id}>
                  <td className="px-4 py-3 font-medium text-slate-900">{ln.item_name}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{ln.hsn_code}</td>
                  <td className="px-4 py-3 text-right">{ln.qty}</td>
                  <td className="px-4 py-3 text-right">₹{ln.rate}</td>
                  <td className="px-4 py-3 text-right">₹{ln.taxable_value}</td>
                  <td className="px-4 py-3 text-right">{ln.gst_percent}%</td>
                  <td className="px-4 py-3 text-right">₹{ln.cgst_amount}</td>
                  <td className="px-4 py-3 text-right">₹{ln.sgst_amount}</td>
                  <td className="px-4 py-3 text-right">₹{ln.igst_amount}</td>
                  <td className="px-4 py-3 text-right font-bold">₹{ln.line_total}</td>
                </tr>
              ))}
            </tbody>
            <tfoot className="border-t border-slate-200 bg-slate-50 font-bold">
              <tr>
                <td colSpan={4} className="px-4 py-3 text-xs text-slate-600">
                  {invoice.amount_in_words}
                </td>
                <td className="px-4 py-3 text-right">₹{invoice.taxable_total}</td>
                <td className="px-4 py-3"></td>
                <td className="px-4 py-3 text-right">₹{invoice.cgst_total}</td>
                <td className="px-4 py-3 text-right">₹{invoice.sgst_total}</td>
                <td className="px-4 py-3 text-right">₹{invoice.igst_total}</td>
                <td className="px-4 py-3 text-right text-base text-slate-900">
                  ₹{invoice.grand_total}
                </td>
              </tr>
            </tfoot>
          </table>
        </div>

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

        {invoice.credit_note && (
          <div className="rounded-xl border border-slate-300 bg-slate-100 p-4 text-sm text-slate-800">
            Cancelled via Credit Note{" "}
            <span className="font-mono font-bold">
              {invoice.credit_note.credit_note_number}
            </span>{" "}
            on {invoice.credit_note.credit_note_date} — Reason: {invoice.credit_note.reason}
          </div>
        )}

        {invoice.status !== "CANCELLED" && (
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            {invoice.status === "POSTED" && (
              <button
                type="button"
                onClick={async () => {
                  setMsg(null);
                  try {
                    await api.dispatchInvoice(invoice.id);
                    await load();
                    setMsg({ type: "ok", text: "Dispatched and posted to stock ledger." });
                  } catch (err) {
                    setMsg({
                      type: "err",
                      text: err instanceof ApiError ? err.message : "Dispatch failed",
                    });
                  }
                }}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
              >
                <Truck className="h-4 w-4" />
                Dispatch Goods
              </button>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                placeholder="Cancellation reason..."
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="button"
                onClick={async () => {
                  if (!cancelReason.trim()) {
                    setMsg({ type: "err", text: "Cancellation reason is required." });
                    return;
                  }
                  setMsg(null);
                  try {
                    await api.cancelInvoice(invoice.id, cancelReason.trim());
                    await load();
                    setMsg({
                      type: "ok",
                      text: "Invoice cancelled and Credit Note issued.",
                    });
                  } catch (err) {
                    setMsg({
                      type: "err",
                      text: err instanceof ApiError ? err.message : "Cancel failed",
                    });
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
              >
                <XCircle className="h-4 w-4" />
                Cancel via Credit Note
              </button>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
