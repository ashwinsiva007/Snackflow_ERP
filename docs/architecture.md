# SnackFlow ERP — Phase 1 Architecture & Design Notes

## 1. Monorepo Layout

- `backend/app/core/`: configuration, SQLAlchemy 2.x engine/session, `Decimal` & JSONB helpers, bcrypt/JWT security.
- `backend/app/models/`: SQLAlchemy 2.x ORM models (`users`, `app_settings`, `audit_log`, `units`, `unit_conversions`, `items`, `customers`, `suppliers`, `price_list`, `boms`, `bom_lines`, `purchases`, `purchase_lines`, `production_runs`, `production_consumption`, `cost_entries`, `stock_adjustments`, `stock_ledger`).
- `backend/alembic/versions/0001_initial_schema.py`: schema migration creating all tables, `stock_balances` SQL view, and `prevent_append_only_mutation()` triggers on `stock_ledger` and `audit_log`.
- `backend/app/services/`: transactional domain logic (`ledger.py`, `units.py`, `audit.py`, `purchases.py`, `production.py`, `stock.py`).
- `backend/app/api/routes/`: FastAPI endpoints guarded by `require_roles(...)`.
- `backend/app/seed.py`: idempotent seed script loading Tamil Nadu company settings, 6 users across all 5 roles, 7 units & conversions, 6 items with `OPENING` ledger entries, Murukku family BOM, Retailer A (TN), Distributor B (KA), and flour supplier.

## 2. Ledger & Weighted-Average Valuation

- `stock_ledger` stores `qty_in`, `qty_out`, `rate`, and `avg_rate_after` per movement.
- `post_in` and `post_out` acquire a row-level `SELECT ... FOR UPDATE` lock on `items` to serialize concurrent stock movements.
- On `IN`: `new_avg = ((current_balance * current_avg) + (qty_in * rate)) / (current_balance + qty_in)`.
- On `OUT`: rejected with `InsufficientStockError` if `current_balance - qty_out < 0`, unless `source_type == ADJUSTMENT`.
- `get_ledger` computes running balance using a PostgreSQL window function (`SUM(qty_in - qty_out) OVER (PARTITION BY item_id ORDER BY tx_date, id)`) inside a CTE before applying optional `from`/`to` date filters.

## 3. Product-Family BOM Scaling

- `boms` defines `product_family` (e.g., `MURUKKU`) and `batch_yield_packets` (e.g., `200` for the reference 200 g pack).
- Each `FINISHED` item carries `product_family` and `pack_size_factor` (`1.000000` for 200 g; `2.500000` for 500 g).
- `expected_output = (batches * batch_yield_packets) / pack_size_factor`.
- `PER_BATCH` lines (raw materials) scale with `batches`; `PER_PACKET` lines (packaging) scale with `expected_output`.
