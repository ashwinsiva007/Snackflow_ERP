"use client";

const STYLES: Record<string, string> = {
  SUBMITTED: "bg-sky-100 text-sky-800 border-sky-200",
  APPROVED: "bg-indigo-100 text-indigo-800 border-indigo-200",
  PENDING_PRODUCTION: "bg-amber-100 text-amber-800 border-amber-200",
  INVOICED: "bg-purple-100 text-purple-800 border-purple-200",
  POSTED: "bg-blue-100 text-blue-800 border-blue-200",
  DISPATCHED: "bg-emerald-100 text-emerald-800 border-emerald-200",
  REJECTED: "bg-rose-100 text-rose-800 border-rose-200",
  CANCELLED: "bg-slate-200 text-slate-700 border-slate-300",
  PENDING_SYNC: "bg-amber-100 text-amber-900 border-amber-300",
};

export function StatusBadge({ status }: { status: string }) {
  const cls = STYLES[status] || "bg-slate-100 text-slate-800 border-slate-200";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${cls}`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}
