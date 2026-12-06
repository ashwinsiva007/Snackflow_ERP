"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { Invoice } from "@/lib/types";

export default function AdminInvoicesPage() {
  const [invoices, setInvoices] = useState<Invoice[]>([]);

  useEffect(() => {
    api.getInvoices().then(setInvoices);
  }, []);

  return (
    <AppShell allowedRoles={["admin"]} title="GST Tax Invoices">
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Invoice No</th>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Supply</th>
              <th className="px-4 py-3 text-right">Taxable</th>
              <th className="px-4 py-3 text-right">Tax</th>
              <th className="px-4 py-3 text-right">Grand Total</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {invoices.map((inv) => (
              <tr key={inv.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                  {inv.invoice_number}
                </td>
                <td className="px-4 py-3 text-slate-600">{inv.invoice_date}</td>
                <td className="px-4 py-3 font-medium text-slate-900">{inv.customer_name}</td>
                <td className="px-4 py-3 text-xs font-semibold text-slate-600">
                  {inv.supply_type.replace(/_/g, " ")}
                </td>
                <td className="px-4 py-3 text-right">₹{inv.taxable_total}</td>
                <td className="px-4 py-3 text-right">₹{inv.tax_total}</td>
                <td className="px-4 py-3 text-right font-bold text-slate-900">
                  ₹{inv.grand_total}
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={inv.status} />
                </td>
                <td className="px-4 py-3 text-right">
                  <Link
                    href={`/admin/invoices/${inv.id}`}
                    className="text-xs font-semibold text-brand-600 hover:underline"
                  >
                    Open →
                  </Link>
                </td>
              </tr>
            ))}
            {invoices.length === 0 && (
              <tr>
                <td colSpan={9} className="px-4 py-8 text-center text-slate-500">
                  No invoices generated yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
