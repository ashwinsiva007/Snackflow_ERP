# SnackFlow ERP — Architecture & Design (`docs/DESIGN.md`)

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ orders : places
    users ||--o{ production_runs : logs
    users ||--o{ audit_log : records
    units ||--o{ items : base_unit
    items ||--o{ stock_ledger : movements
    items ||--o{ bom_lines : consumes
    boms ||--|{ bom_lines : defines
    boms ||--o{ production_runs : uses
    production_runs ||--|{ production_consumption : tracks
    production_runs ||--o{ cost_entries : allocates
    suppliers ||--o{ purchases : supplies
    purchases ||--|{ purchase_lines : contains
    customers ||--o{ orders : places
    orders ||--|{ order_lines : contains
    orders ||--o| invoices : generates
    invoices ||--|{ invoice_lines : contains
    invoices ||--o| dispatches : ships
    invoices ||--o| credit_notes : cancels
    customers ||--o{ payments : pays
    payments ||--o{ payment_allocations : settles
    invoices ||--o{ payment_allocations : receives
```

## 2. Append-Only Stock Ledger & Derived Balances

- Stock balances are **never** stored on `items` or overwritten in a balance table.
- `stock_ledger` is strictly append-only (enforced by PostgreSQL `BEFORE UPDATE OR DELETE` trigger `trg_stock_ledger_immutable`). Every row records `source_type` (`OPENING`, `PURCHASE`, `PRODUCTION_ISSUE`, `PRODUCTION_OUTPUT`, `PRODUCTION_WASTE`, `DISPATCH`, `ADJUSTMENT`, `CREDIT_NOTE`) and `source_id`.
- Current balances are computed dynamically via the `stock_balances` SQL view (`SUM(qty_in) - SUM(qty_out)`).
- Chronological ledger history (`GET /stock/ledger`) computes running balance via a PostgreSQL window function (`SUM(qty_in - qty_out) OVER (PARTITION BY item_id ORDER BY tx_date, id)`) inside a CTE **before** filtering by `from`/`to` dates so historical balances remain accurate.
- `post_in` / `post_out` acquire `SELECT ... FOR UPDATE` on `items` to serialize concurrent movements. `post_out` rejects negative stock unless `source_type == ADJUSTMENT`.

## 3. Family BOMs, Consumption & Strict Variance

- `boms` is keyed by `product_family` (`MURUKKU`, `batch_yield_packets = 200`), and `FINISHED` items carry `product_family` + `pack_size_factor` (`1.0` for 200 g; `2.5` for 500 g). Expected yield is `(batches × batch_yield_packets) / pack_size_factor`.
- `PER_BATCH` lines (raw materials) scale by `batches`; `PER_PACKET` lines (pouches, cartons) scale by `expected_output`.
- Variance is `((actual - planned) / planned) × 100` (`ROUND_HALF_UP`). Flags trigger **strictly** when `abs(variance_pct) > tolerance_percent` (`> 3.000%`), so `-3.0000%` pouches are not flagged while `-10.0000%` cartons and `+5.0000%` oil are flagged.

## 4. Unit Conversions

- All persisted quantities use the item's base unit (`kg`, `L`, `piece`, `packet`).
- Inputs in alternate units (`g`, `ml`, `carton`) convert at API boundaries via `unit_conversions` (item-specific override first, then global rule such as `1 kg = 1000 g`, `1 carton = 20 packets`, with reverse-factor fallback).

## 5. Costing & Weighted-Average Valuation

- Every `stock_ledger` row carries `rate` (`NUMERIC(14,4)`) and `avg_rate_after`. On `IN` rows: `new_avg = ((bal * cur_avg) + (qty_in * rate)) / (bal + qty_in)`. On `OUT` rows: issued at `cur_avg`.
- Production run cost per good packet = `(raw_materials_at_avg + packaging_at_avg + labour + gas_power + other) / actual_good_output`, rounded `ROUND_HALF_UP` to 2 decimals.

## 6. GST & Gap-Free Financial Year Invoice Numbering

- Company state (`Tamil Nadu`, code `33`) vs customer state determines `INTRA_STATE` (50% CGST + 50% SGST) vs `INTER_STATE` (100% IGST), rounded `ROUND_HALF_UP` at the **invoice-line** level. Header totals equal exact sums of line columns.
- Financial year (`April–March`, e.g. `2026-27/0001`, credit notes `CN/2026-27/0001`) uses `fy_counters` locked `FOR UPDATE` inside the invoice transaction, making sequence numbers concurrency-safe and gap-free across rollbacks.

## 7. Audit Trail & Reconciliation

- `audit_log` records `user_id`, `timestamp`, `entity`, `entity_id`, `action`, `before_json`, and `after_json` (`JSONB`) on orders, invoices, credit notes, payments, purchases, production runs, and adjustments, protected by an immutability trigger.
- `GET /audit/reconcile` (`python -m app.reconcile`) recomputes all ledger balances and invoice line sums to verify zero drift.
