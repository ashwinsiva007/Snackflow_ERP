"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Boxes,
  ClipboardList,
  CreditCard,
  Factory,
  FileSpreadsheet,
  FileText,
  History,
  LogOut,
  PlusCircle,
  Settings2,
  ShoppingBag,
  ShoppingCart,
  Wifi,
  WifiOff,
} from "lucide-react";
import { roleHomePath, useAuth } from "@/lib/auth";
import type { UserRole } from "@/lib/types";

interface NavItem {
  href: string;
  label: string;
  icon: React.ReactNode;
}

const NAV_BY_ROLE: Record<UserRole, NavItem[]> = {
  salesman: [
    { href: "/salesman/new-order", label: "New Order", icon: <PlusCircle className="h-5 w-5" /> },
    { href: "/salesman/orders", label: "My Orders", icon: <ShoppingBag className="h-5 w-5" /> },
    { href: "/salesman/summary", label: "Summary", icon: <BarChart3 className="h-5 w-5" /> },
  ],
  admin: [
    { href: "/admin/orders", label: "Orders", icon: <ClipboardList className="h-4 w-4" /> },
    { href: "/admin/invoices", label: "Invoices", icon: <FileText className="h-4 w-4" /> },
    { href: "/admin/payments", label: "Payments", icon: <CreditCard className="h-4 w-4" /> },
    { href: "/admin/masters", label: "Masters", icon: <Settings2 className="h-4 w-4" /> },
    { href: "/inventory", label: "Inventory", icon: <Boxes className="h-4 w-4" /> },
    { href: "/reports", label: "Reports", icon: <FileSpreadsheet className="h-4 w-4" /> },
    { href: "/owner", label: "Dashboard", icon: <BarChart3 className="h-4 w-4" /> },
    { href: "/audit", label: "Audit Log", icon: <History className="h-4 w-4" /> },
  ],
  production: [
    { href: "/production/runs", label: "Production Runs", icon: <Factory className="h-4 w-4" /> },
    { href: "/production/runs/new", label: "Log Run", icon: <PlusCircle className="h-4 w-4" /> },
    { href: "/production/purchases/new", label: "Record Purchase", icon: <ShoppingCart className="h-4 w-4" /> },
    { href: "/inventory", label: "Inventory", icon: <Boxes className="h-4 w-4" /> },
  ],
  accountant: [
    { href: "/reports", label: "Reports Hub", icon: <FileSpreadsheet className="h-4 w-4" /> },
    { href: "/inventory", label: "Inventory", icon: <Boxes className="h-4 w-4" /> },
    { href: "/audit", label: "Audit Log", icon: <History className="h-4 w-4" /> },
  ],
  owner: [
    { href: "/owner", label: "Owner Dashboard", icon: <BarChart3 className="h-4 w-4" /> },
    { href: "/reports", label: "Reports Hub", icon: <FileSpreadsheet className="h-4 w-4" /> },
    { href: "/inventory", label: "Inventory", icon: <Boxes className="h-4 w-4" /> },
  ],
};

export function AppShell({
  allowedRoles,
  title,
  children,
}: {
  allowedRoles: UserRole[];
  title: string;
  children: React.ReactNode;
}) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [online, setOnline] = useState(true);

  useEffect(() => {
    setOnline(typeof navigator !== "undefined" ? navigator.onLine : true);
    const onUp = () => setOnline(true);
    const onDown = () => setOnline(false);
    window.addEventListener("online", onUp);
    window.addEventListener("offline", onDown);
    return () => {
      window.removeEventListener("online", onUp);
      window.removeEventListener("offline", onDown);
    };
  }, []);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    } else if (!loading && user && !allowedRoles.includes(user.role)) {
      router.replace(roleHomePath(user.role));
    }
  }, [loading, user, allowedRoles, router]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading SnackFlow ERP...
      </div>
    );
  }

  if (!allowedRoles.includes(user.role)) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 p-6 text-center">
        <p className="text-lg font-semibold text-slate-900">Access Restricted</p>
        <p className="text-sm text-slate-600">
          Your role ({user.role}) does not have permission for this screen.
        </p>
        <Link
          href={roleHomePath(user.role)}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white"
        >
          Go to Home
        </Link>
      </div>
    );
  }

  const navItems = NAV_BY_ROLE[user.role];
  const isSalesman = user.role === "salesman";

  if (isSalesman) {
    return (
      <div className="mx-auto flex min-h-screen max-w-md flex-col bg-slate-50 pb-20">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 shadow-sm">
          <div className="flex items-center gap-2.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/logo.png" alt="SnackFlow ERP" className="h-8 w-8 shrink-0 object-contain" />
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-brand-600">
                SnackFlow Sales
              </p>
              <h1 className="text-base font-bold text-slate-900">{title}</h1>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-medium ${
                online
                  ? "bg-emerald-50 text-emerald-700"
                  : "bg-amber-100 text-amber-800"
              }`}
            >
              {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              {online ? "Online" : "Offline"}
            </span>
            <button
              onClick={logout}
              aria-label="Sign out"
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 p-3">{children}</main>

        <nav className="fixed bottom-0 left-0 right-0 z-30 mx-auto flex max-w-md border-t border-slate-200 bg-white">
          {navItems.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex flex-1 flex-col items-center justify-center gap-1 py-2.5 text-xs font-medium ${
                  active ? "text-brand-600" : "text-slate-500"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-60 flex-col border-r border-slate-200 bg-white md:flex">
        <div className="flex items-center gap-2.5 border-b border-slate-200 px-5 py-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logo.png" alt="SnackFlow ERP" className="h-9 w-9 shrink-0 object-contain" />
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-brand-600">
              SnackFlow ERP
            </p>
            <p className="mt-0.5 text-sm font-semibold text-slate-900">{user.full_name}</p>
            <p className="text-xs capitalize text-slate-500">{user.role}</p>
          </div>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => {
            const active =
              pathname === item.href ||
              (item.href !== "/production/runs" && pathname.startsWith(item.href + "/"));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-brand-50 text-brand-700"
                    : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-slate-200 p-3">
          <button
            onClick={logout}
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3.5">
          <h1 className="text-lg font-bold text-slate-900">{title}</h1>
          <div className="flex items-center gap-3 md:hidden">
            <span className="text-xs font-medium text-slate-600">{user.username}</span>
            <button onClick={logout} className="text-xs font-semibold text-brand-600">
              Sign out
            </button>
          </div>
        </header>
        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
