import type {
  AuditLogRow,
  AuthUser,
  Bom,
  CostEntry,
  Customer,
  Invoice,
  InvoiceShareLinks,
  Item,
  Order,
  OrderStockCheckResponse,
  OutstandingSummary,
  OwnerDashboardData,
  Payment,
  PriceListEntry,
  ProductionCostSummary,
  ProductionPreviewResponse,
  ProductionRun,
  Purchase,
  SalesmanCustomerSummary,
  StockLedgerRow,
  StockSummaryResponse,
  Supplier,
  TokenResponse,
  Unit,
  UnitConversion,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const TOKEN_KEY = "snackflow_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });

  if (res.status === 401) {
    setStoredToken(null);
    if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
    throw new ApiError(401, "Session expired. Please sign in again.");
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      } else if (Array.isArray(errBody?.detail)) {
        detail = errBody.detail.map((d: { msg?: string }) => d.msg || "").join(", ");
      }
    } catch {
      // ignore parse failure
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export async function downloadProtectedFile(
  path: string,
  filename: string
): Promise<void> {
  const token = getStoredToken();
  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(`${API_BASE_URL}${path}`, { headers });
  if (!res.ok) {
    throw new ApiError(res.status, `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  login: (username: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  me: () => request<AuthUser>("/auth/me"),

  // Masters
  getUnits: () => request<Unit[]>("/masters/units"),
  getUnitConversions: () => request<UnitConversion[]>("/masters/unit-conversions"),
  getItems: () => request<Item[]>("/masters/items"),
  createItem: (body: Record<string, unknown>) =>
    request<Item>("/masters/items", { method: "POST", body: JSON.stringify(body) }),
  updateItem: (id: number, body: Record<string, unknown>) =>
    request<Item>(`/masters/items/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  getCustomers: () => request<Customer[]>("/masters/customers"),
  createCustomer: (body: Record<string, unknown>) =>
    request<Customer>("/masters/customers", { method: "POST", body: JSON.stringify(body) }),
  getSuppliers: () => request<Supplier[]>("/masters/suppliers"),
  getPriceList: () => request<PriceListEntry[]>("/masters/price-list"),
  createPriceListEntry: (body: Record<string, unknown>) =>
    request<PriceListEntry>("/masters/price-list", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getBoms: () => request<Bom[]>("/masters/boms"),

  // Orders
  getOrders: () => request<Order[]>("/orders"),
  getOrder: (id: number) => request<Order>(`/orders/${id}`),
  createOrder: (body: {
    customer_id: number;
    client_uuid?: string;
    order_date?: string;
    notes?: string;
    lines: { item_id: number; qty: string; unit?: string }[];
  }) =>
    request<Order>("/orders", { method: "POST", body: JSON.stringify(body) }),
  updateOrder: (
    id: number,
    body: {
      notes?: string;
      lines: { item_id: number; qty: string; unit?: string; unit_price?: string }[];
    }
  ) =>
    request<Order>(`/orders/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  getOrderStockCheck: (id: number) =>
    request<OrderStockCheckResponse>(`/orders/${id}/stock-check`),
  approveOrder: (id: number, generateInvoice = false) =>
    request<Order>(`/orders/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ generate_invoice: generateInvoice }),
    }),
  rejectOrder: (id: number, reason?: string) =>
    request<Order>(`/orders/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  holdOrder: (id: number, reason?: string) =>
    request<Order>(`/orders/${id}/hold`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  raiseInvoiceForOrder: (id: number) =>
    request<Invoice>(`/orders/${id}/invoice`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  getSalesmanSummary: () =>
    request<SalesmanCustomerSummary[]>("/orders/sales-summary"),

  // Invoices
  getInvoices: () => request<Invoice[]>("/invoices"),
  getInvoice: (id: number) => request<Invoice>(`/invoices/${id}`),
  dispatchInvoice: (id: number, notes?: string) =>
    request<unknown>(`/invoices/${id}/dispatch`, {
      method: "POST",
      body: JSON.stringify({ notes }),
    }),
  cancelInvoice: (id: number, reason: string) =>
    request<unknown>(`/invoices/${id}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  getInvoiceShareLinks: (id: number) =>
    request<InvoiceShareLinks>(`/invoices/${id}/share-links`),

  // Payments
  getPayments: () => request<Payment[]>("/payments"),
  createPayment: (body: {
    customer_id: number;
    amount: string;
    payment_date?: string;
    mode: string;
    reference?: string;
    allocations?: { invoice_id: number; amount: string }[];
    invoice_id?: number;
  }) =>
    request<Payment>("/payments", { method: "POST", body: JSON.stringify(body) }),
  getOutstanding: (customerId?: number) =>
    request<OutstandingSummary>(
      customerId ? `/payments/outstanding?customer_id=${customerId}` : "/payments/outstanding"
    ),

  // Purchases & Production
  getPurchases: () => request<Purchase[]>("/purchases"),
  createPurchase: (body: {
    supplier_id: number;
    purchase_date?: string;
    invoice_ref?: string;
    notes?: string;
    lines: { item_id: number; qty: string; unit?: string; rate: string }[];
  }) =>
    request<Purchase>("/purchases", { method: "POST", body: JSON.stringify(body) }),
  getProductionRuns: () => request<ProductionRun[]>("/production-runs"),
  getProductionRun: (id: number) => request<ProductionRun>(`/production-runs/${id}`),
  previewProductionRun: (body: Record<string, unknown>) =>
    request<ProductionPreviewResponse>("/production-runs/preview", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  createProductionRun: (body: Record<string, unknown>) =>
    request<ProductionRun>("/production-runs", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  addProductionCost: (
    runId: number,
    body: { cost_type: string; amount: string; description?: string }
  ) =>
    request<CostEntry>(`/production-runs/${runId}/costs`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getProductionCostSummary: (runId: number) =>
    request<ProductionCostSummary>(`/production-runs/${runId}/cost-summary`),

  // Stock
  getStockSummary: (itemType?: string) =>
    request<StockSummaryResponse>(
      itemType ? `/stock/summary?item_type=${itemType}` : "/stock/summary"
    ),
  getStockLedger: (itemId: number, from?: string, to?: string) => {
    const params = new URLSearchParams({ item: String(itemId) });
    if (from) params.set("from", from);
    if (to) params.set("to", to);
    return request<StockLedgerRow[]>(`/stock/ledger?${params.toString()}`);
  },
  createStockAdjustment: (body: {
    item_id: number;
    qty_delta: string;
    unit?: string;
    reason: string;
  }) =>
    request<unknown>("/stock/adjustments", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  // Reports, Dashboard, Audit
  getReport: (reportSlug: string, params: Record<string, string>) => {
    const qs = new URLSearchParams(params).toString();
    return request<Record<string, unknown>>(`/reports/${reportSlug}${qs ? `?${qs}` : ""}`);
  },
  getOwnerDashboard: () => request<OwnerDashboardData>("/dashboard/owner"),
  getAuditLogs: (params: Record<string, string> = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request<AuditLogRow[]>(`/audit/logs${qs ? `?${qs}` : ""}`);
  },
  reconcile: () =>
    request<{
      status: string;
      items_checked: number;
      invoices_checked: number;
      difference_count: number;
      stock_differences: unknown[];
      invoice_differences: unknown[];
    }>("/audit/reconcile"),
};
