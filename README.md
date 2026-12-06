# SnackFlow ERP — Order-to-Audit System

Prototype Order-to-Audit ERP for a small South Indian snack manufacturer:
- **Phase 1**: Core Schema, Append-Only Stock Ledger, RBAC Auth & Masters, Purchases, Production Runs & Costing, Stock Reports, Seed, and Postgres Tests.
- **Phase 2**: Sales Orders (idempotent offline sync), Stock Sufficiency Checks, GST Tax Invoices (April–March FY numbering), Dispatch & Credit Note Cancellation, Payments & Ageing, PDF + Share Links, Reports (JSON/CSV/XLSX/PDF), Owner Dashboard, and Ledger Reconcile.

## Stack (Fixed)

- **Python 3.12**, **FastAPI**, **SQLAlchemy 2.x**, **Alembic**, **PostgreSQL 16**, **pytest**, **Docker Compose**, **ReportLab**, **OpenPyXL**

## Quick Start

1. Start PostgreSQL 16 and the FastAPI service (automatically runs `alembic upgrade head`):
   ```bash
   docker compose up --build
   ```
2. Load the seed dataset (idempotent):
   ```bash
   docker compose exec api python -m app.seed
   ```
3. Run the PostgreSQL integration & benchmark tests:
   ```bash
   docker compose exec api pytest
   ```
4. Run the ledger & invoice reconciliation CLI:
   ```bash
   docker compose exec api python -m app.reconcile
   ```
5. Auto-generated OpenAPI docs: `http://localhost:8000/docs` | Health check: `http://localhost:8000/health`

## Seeded Test Users

| Username | Role | Password |
| --- | --- | --- |
| `admin` | `admin` | `admin123` |
| `production` | `production` | `prod123` |
| `accountant` | `accountant` | `acct123` |
| `owner` | `owner` | `owner123` |
| `salesman_a` | `salesman` | `sales123` |
| `salesman_b` | `salesman` | `sales123` |

## Key Modelling Assumptions & Rules

- **HSN Code Assumption**: `Murukku 200 g` uses HSN `19059090` (Indian GST Chapter 1905 for traditional savoury snacks / namkeen) at 5% GST.
- **No Floats**: All money (`NUMERIC(14, 2)`), rates (`NUMERIC(14, 4)`), and quantities (`NUMERIC(14, 3)`) use `Decimal` only (`ROUND_HALF_UP` at invoice-line level).
- **Append-Only Ledger**: `stock_ledger` and `audit_log` are protected by PostgreSQL triggers (`prevent_append_only_mutation`). Balances are derived dynamically via the `stock_balances` SQL view.
- **FY Invoice Numbering**: April–March financial years (`2026-27/0001`, credit notes `CN/2026-27/0001`) backed by row-locked `fy_counters` for gap-free concurrency safety.
- **Product-Family BOMs**: `boms.product_family` + `items.pack_size_factor` allow adding new pack sizes (e.g. `Murukku 500 g` with `pack_size_factor = 2.5`) without any code changes.
- **Strict Variance Tolerance**: Variance is flagged only when `abs(variance_pct) > tolerance_percent` (default `3.000%`). Thus `-3.0000%` is NOT flagged, while `-10.0000%` and `+5.0000%` ARE flagged.
