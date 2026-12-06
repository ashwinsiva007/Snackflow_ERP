export type UserRole = "salesman" | "admin" | "production" | "accountant" | "owner";

export interface AuthUser {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  role: UserRole;
  username: string;
}

export interface Unit {
  id: number;
  code: string;
  name: string;
}

export interface UnitConversion {
  id: number;
  from_unit_id: number;
  to_unit_id: number;
  factor: string;
  item_id: number | null;
}

export type ItemType = "RAW" | "PACKAGING" | "FINISHED";

export interface Item {
  id: number;
  sku: string;
  name: string;
  item_type: ItemType;
  base_unit_id: number;
  hsn_code: string | null;
  gst_percent: string;
  reorder_level: string;
  selling_price: string | null;
  product_family: string | null;
  pack_size_factor: string;
  is_active: boolean;
}

export interface Customer {
  id: number;
  name: string;
  gstin: string | null;
  state: string;
  state_code: string;
  customer_type: "RETAILER" | "DISTRIBUTOR";
  phone: string | null;
  address: string | null;
  salesman_id: number | null;
  is_active: boolean;
}

export interface Supplier {
  id: number;
  name: string;
  gstin: string | null;
  state: string | null;
  state_code: string | null;
  is_active: boolean;
}

export interface PriceListEntry {
  id: number;
  item_id: number;
  customer_id: number | null;
  price: string;
  effective_from: string | null;
  is_active: boolean;
}

export interface BomLine {
  id: number;
  item_id: number;
  qty: string;
  unit_id: number;
  basis: "PER_BATCH" | "PER_PACKET";
}

export interface Bom {
  id: number;
  name: string;
  product_family: string;
  product_id: number | null;
  batch_yield_packets: string;
  is_active: boolean;
  lines: BomLine[];
}

export type OrderStatus =
  | "SUBMITTED"
  | "APPROVED"
  | "PENDING_PRODUCTION"
  | "INVOICED"
  | "DISPATCHED"
  | "REJECTED"
  | "CANCELLED";

export interface OrderLine {
  id: number;
  item_id: number;
  input_qty: string;
  input_unit_id: number;
  qty_packets: string;
  unit_price: string;
  line_total: string;
}

export interface Order {
  id: number;
  order_number: string;
  client_uuid: string;
  salesman_id: number;
  customer_id: number;
  order_date: string;
  status: OrderStatus;
  notes: string | null;
  rejection_reason: string | null;
  total_amount: string;
  approved_by: number | null;
  approved_at: string | null;
  created_at: string;
  lines: OrderLine[];
}

export interface OrderStockCheckLine {
  item_id: number;
  item_name: string;
  required_qty: string;
  available_qty: string;
  shortage_qty: string;
  sufficient: boolean;
  message: string;
}

export interface OrderStockCheckResponse {
  order_id: number;
  order_number: string;
  status: string;
  all_sufficient: boolean;
  lines: OrderStockCheckLine[];
}

export interface SalesmanCustomerSummary {
  customer_id: number;
  customer_name: string;
  order_count: number;
  total_qty_packets: string;
  total_amount: string;
}

export interface InvoiceLine {
  id: number;
  item_id: number;
  item_name: string;
  hsn_code: string | null;
  qty: string;
  rate: string;
  taxable_value: string;
  gst_percent: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  line_total: string;
}

export interface CreditNote {
  id: number;
  credit_note_number: string;
  financial_year: string;
  invoice_id: number;
  credit_note_date: string;
  reason: string;
  grand_total: string;
}

export interface Invoice {
  id: number;
  invoice_number: string;
  financial_year: string;
  order_id: number | null;
  customer_id: number;
  invoice_date: string;
  status: "POSTED" | "DISPATCHED" | "CANCELLED";
  company_state: string;
  company_state_code: string;
  company_gstin: string;
  customer_name: string;
  customer_gstin: string | null;
  place_of_supply: string;
  supply_type: "INTRA_STATE" | "INTER_STATE";
  taxable_total: string;
  cgst_total: string;
  sgst_total: string;
  igst_total: string;
  tax_total: string;
  grand_total: string;
  amount_in_words: string;
  created_at: string;
  lines: InvoiceLine[];
  credit_note: CreditNote | null;
}

export interface InvoiceShareLinks {
  invoice_id: number;
  invoice_number: string;
  pdf_url: string;
  whatsapp_link: string;
  mailto_link: string;
}

export interface Payment {
  id: number;
  payment_number: string;
  customer_id: number;
  amount: string;
  payment_date: string;
  mode: "CASH" | "UPI" | "NEFT_RTGS" | "CHEQUE" | "BANK_TRANSFER";
  reference: string | null;
  notes: string | null;
  allocations: { id: number; invoice_id: number; allocated_amount: string }[];
}

export interface OutstandingSummary {
  as_of_date: string;
  total_outstanding: string;
  invoices: {
    invoice_id: number;
    invoice_number: string;
    invoice_date: string;
    customer_id: number;
    customer_name: string;
    grand_total: string;
    paid_amount: string;
    outstanding_amount: string;
    age_days: number;
    ageing_bucket: string;
  }[];
  customers: {
    customer_id: number;
    customer_name: string;
    total_invoiced: string;
    total_allocated_paid: string;
    total_payments_received: string;
    unallocated_credit: string;
    outstanding_amount: string;
    ageing: {
      bucket_0_30: string;
      bucket_31_60: string;
      bucket_61_90: string;
      bucket_90_plus: string;
    };
  }[];
}

export interface StockSummaryItem {
  item_id: number;
  sku: string;
  name: string;
  item_type: ItemType;
  base_unit: string;
  opening: string;
  receipts: string;
  issues: string;
  adjustments: string;
  closing: string;
  avg_rate: string;
  stock_value: string;
  below_reorder_level: boolean;
}

export interface StockSummaryResponse {
  items: StockSummaryItem[];
  by_type: Record<string, StockSummaryItem[]>;
}

export interface StockLedgerRow {
  id: number;
  item_id: number;
  tx_date: string;
  source_type: string;
  source_id: number;
  qty_in: string;
  qty_out: string;
  rate: string;
  avg_rate_after: string;
  running_balance: string;
  notes: string | null;
}

export interface Purchase {
  id: number;
  purchase_number: string;
  supplier_id: number;
  purchase_date: string;
  invoice_ref: string | null;
  total_amount: string;
  lines: {
    id: number;
    item_id: number;
    input_qty: string;
    input_unit_id: number;
    base_qty: string;
    rate: string;
    line_total: string;
  }[];
}

export interface ProductionConsumption {
  id: number;
  item_id: number;
  planned_qty: string;
  actual_qty: string;
  variance_pct: string;
  flagged: boolean;
  unit_cost: string;
}

export interface CostEntry {
  id: number;
  production_run_id: number;
  cost_type: "LABOUR" | "GAS_POWER" | "OTHER";
  amount: string;
  description: string | null;
  created_at: string;
}

export interface ProductionRun {
  id: number;
  run_number: string;
  product_id: number;
  bom_id: number;
  batches: string;
  expected_output: string;
  actual_output: string;
  damaged_pouches: string;
  yield_variance_pct: string;
  yield_flagged: boolean;
  status: string;
  tolerance_percent: string;
  run_date: string;
  notes: string | null;
  consumptions: ProductionConsumption[];
  cost_entries: CostEntry[];
}

export interface ProductionPreviewResponse {
  product_id: number;
  product_name: string;
  bom_id: number;
  batches: string;
  tolerance_percent: string;
  expected_output: string;
  actual_output: string;
  damaged_pouches: string;
  yield_variance_pct: string;
  yield_flagged: boolean;
  lines: {
    item_id: number;
    item_name: string;
    item_type: ItemType;
    unit_code: string;
    planned_qty: string;
    actual_qty: string;
    variance_pct: string;
    flagged: boolean;
  }[];
}

export interface ProductionCostSummary {
  production_run_id: number;
  run_number: string;
  product_id: number;
  good_output: string;
  raw_material_cost: string;
  packaging_cost: string;
  overhead_cost: string;
  labour_cost: string;
  gas_power_cost: string;
  other_overhead_cost: string;
  total_cost: string;
  cost_per_good_packet: string;
  items: {
    item_id: number;
    item_name: string;
    item_type: ItemType;
    actual_qty: string;
    unit_cost: string;
    line_cost: string;
  }[];
}

export interface AuditLogRow {
  id: number;
  user_id: number | null;
  username: string;
  timestamp: string;
  entity: string;
  entity_id: number;
  action: string;
  before_json: Record<string, unknown> | null;
  after_json: Record<string, unknown> | null;
}

export interface OwnerDashboardData {
  as_of_date: string;
  today_orders: {
    count: number;
    total_amount: string;
    orders: { id: number; order_number: string; status: string; total_amount: string }[];
  };
  stock_levels: {
    item_id: number;
    sku: string;
    name: string;
    item_type: ItemType;
    closing: string;
    below_reorder_level: boolean;
  }[];
  low_stock_alerts: {
    item_id: number;
    sku: string;
    name: string;
    closing: string;
  }[];
  variance_alerts: {
    run_id: number;
    run_number: string;
    run_date: string;
    product_name: string;
    yield_variance_pct: string;
    yield_flagged: boolean;
    flagged_inputs: {
      item_name: string;
      planned_qty: string;
      actual_qty: string;
      variance_pct: string;
    }[];
  }[];
  latest_product_margins: {
    item_id: number;
    sku: string;
    product_name: string;
    latest_run_number: string | null;
    selling_price: string;
    cost_per_packet: string;
    margin_per_packet: string;
    margin_pct: string;
  }[];
  total_outstanding_dues: string;
}
