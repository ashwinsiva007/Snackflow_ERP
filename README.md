# SnackFlow ERP — Order-to-Audit System

An Order-to-Audit ERP prototype for a small South Indian snack manufacturer (NIT Trichy internship shortlisting task), prioritizing accounting correctness, append-only inventory traceability, and mobile-first field order capture.

## Stack & Why

- **Backend**: **Python 3.12**, **FastAPI**, **SQLAlchemy 2.x**, **Alembic**, and **PostgreSQL 16** — chosen for native `NUMERIC` (`Decimal`) precision, row-level `FOR UPDATE` locking on stock and FY invoice counters, SQL views/window functions for derived balances, and PostgreSQL triggers enforcing append-only immutability.
- **Frontend**: **Next.js (App Router, TypeScript)**, **Tailwind CSS**, and an **installable PWA** (`manifest.webmanifest` + service worker + IndexedDB) — chosen for strict role-based routing, fast 360px mobile order entry for salesmen, and offline order capture with idempotent sync.
- **Exports & Testing**: **ReportLab** (GST tax invoice & tabular PDFs), **OpenPyXL** (Excel `.xlsx`), **pytest** (real PostgreSQL integration tests), and **Playwright** (mobile salesman smoke test).

## Hosted Demo Links (Placeholder)

- **Web App (Vercel)**: `https://snackflow-erp.vercel.app` *(placeholder — deploy after approval)*
- **API & Swagger `/docs` (Render / Railway)**: `https://snackflow-api.onrender.com/docs` *(placeholder)*

## Quick Start (One-Command Local Run)

1. Start PostgreSQL 16, FastAPI (`api`), and Next.js (`web`) — migrations apply automatically on startup:
   ```bash
   docker compose up --build
   ```
2. Seed the initial Tamil Nadu factory dataset (idempotent):
   ```bash
   docker compose exec api python -m app.seed
   ```
3. Open:
   - **Web App**: `http://localhost:3000`
   - **API Swagger Docs**: `http://localhost:8000/docs`
   - **Health Check**: `http://localhost:8000/health`

## Test Logins (Per Role)

| Role | Username | Password | Landing Route |
| --- | --- | --- | --- |
| `admin` | `admin` | `admin123` | `/admin/orders` |
| `salesman` (A) | `salesman_a` | `sales123` | `/salesman/new-order` |
| `salesman` (B) | `salesman_b` | `sales123` | `/salesman/new-order` |
| `production` | `production` | `prod123` | `/production/runs` |
| `accountant` | `accountant` | `acct123` | `/reports` |
| `owner` | `owner` | `owner123` | `/owner` |

## Features Mapped to Must / Should / Stretch Tiers

- **Must**: `Decimal`-only arithmetic (`NUMERIC(14,2)/(14,4)/(14,3)`), append-only `stock_ledger` + `stock_balances` SQL view + immutability triggers, unit conversions, RBAC JWT auth, purchases, production runs with BOM variance & cost/packet, idempotent salesman orders (`client_uuid`), stock sufficiency check, GST invoices (CGST+SGST vs IGST, FY sequential numbering), dispatch stock rejection on shortage, credit note cancellation, payments & ageing, audit log.
- **Should**: GST invoice PDF + WhatsApp/mailto share links, 12 financial/inventory/GST reports (JSON/CSV/XLSX/PDF), Owner executive dashboard, Ledger & Invoice Reconciliation endpoint & CLI (`python -m app.reconcile`), `docs/DESIGN.md`, `docs/DEMO_SCRIPT.md`, Playwright E2E smoke test.
- **Stretch**:
  - **(a) Offline PWA order capture**: IndexedDB catalog cache + offline order queue with `Pending Sync` badge + auto-sync using `client_uuid` + service worker app shell caching (`frontend/public/sw.js`).
  - **(b) Reorder levels & low-stock alerts**: `reorder_level` tracking in Inventory & Owner Dashboard.
  - **(d) Tamil language toggle on Production screens**: `EN / தமிழ்` toggle (`frontend/src/lib/i18nProd.ts`).

## Key Modelling Assumptions

- **HSN & GST**: `Murukku 200 g` uses HSN `19059090` (savoury snacks / namkeen under Chapter 1905) at `5.00%` GST.
- **Carton Rounding**: Actual cartons used are entered physically (e.g., `188` good packets / `20` per carton = `9.4` theoretical -> `9` cartons actually used, `-10%` variance flagged).
- **Pouch Consumption**: `damaged_pouches` (`6`, posted as `PRODUCTION_WASTE`) + good pouches (`188`, posted as `PRODUCTION_ISSUE`) = `194` total pouch consumption (`-3.0000%` vs `200` planned).
- **Strict Tolerance Rule**: Variances are flagged ONLY when `abs(variance_pct) > tolerance_percent` (`> 3.000%`). Thus `-3.0000%` pouch variance is **not** flagged, whereas `-10.0000%` carton, `+5.0000%` oil, and `-6.0000%` yield **are** flagged.

## Benchmark Verification & Valuation Note

| Metric | Expected Benchmark | Formula / Implementation Result |
| --- | --- | --- |
| Flour closing balance | `120.000 kg` | `100 + 60 - 40 = 120.000` (weighted avg `43.1250`) |
| Cooking oil closing balance | `19.500 L` | `30 - 10.5 = 19.500` (variance `+5.0000%`, **flagged**) |
| 200 g pouch closing balance | `306.000 piece` | `500 - 188 - 6 = 306.000` (variance `-3.0000%`, **not flagged**) |
| Carton closing balance | `21.000 piece` | `30 - 9 = 21.000` (variance `-10.0000%`, **flagged**) |
| Murukku 200 g after run / after dispatch | `238.000` / `88.000 pkt` | `50 + 188 = 238.000` -> `238 - 150 = 88.000` |
| Yield variance | `-6.0000%` (**flagged**) | `(188 - 200) / 200 = -6.0000%` |
| Retailer A invoice (TN, 150 pkts) | `₹7,875.00` | Taxable `7,500.00` + CGST `187.50` + SGST `187.50` |
| Distributor B shortage & IGST | Shortage `32` (`120 - 88`), IGST | Taxable `6,000.00` + IGST `300.00` = `6,300.00` |
| Retailer A payment ₹4,000 | Outstanding `₹3,875.00` | `7,875.00 - 4,000.00 = 3,875.00` |
| Production cost per packet | `₹31.14` | `(1,725 + 1,470 + 240 + 485 + 135 + 1,800) / 188 = 5,855 / 188 = 31.14` |

**Valuation & Overhead Allocation Note**:
- Using **weighted-average valuation**, purchasing `60 kg @ ₹45` after opening `100 kg @ ₹42` yields `(4,200 + 2,700) / 160 = ₹43.125/kg`, making the `40 kg` flour issue cost **`₹1,725.00`**. Under **FIFO**, those `40 kg` would be drawn from the opening layer at `₹42/kg` (`₹1,680.00`) — weighted average smooths price spikes immediately into current batch margins (`₹45` difference per batch).
- **Overhead Allocation Rule**: All direct run overheads (`LABOUR ₹1,200 + GAS_POWER ₹600 = ₹1,800`) entered against a production run are allocated 100% to that run's **good output** (`188` packets), giving `(4,055 + 1,800) / 188 = ₹31.14` per good packet (`₹18.86` margin against `₹50.00` selling price).

## Running Tests & Reconciliation

```bash
# Backend PostgreSQL test suite (all Phase 1 + Phase 2 unit & benchmark tests)
docker compose exec api pytest

# Ledger & invoice reconciliation check
docker compose exec api python -m app.reconcile

# Frontend Playwright smoke test (with stack running on :3000 & :8000)
cd frontend && npm run test:e2e
```

## Deployment (Render / Railway + Vercel)

1. **PostgreSQL + FastAPI (`api`) on Render or Railway**:
   - Deploy `backend/Dockerfile`, set env vars from `.env.production.example` (`DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS=https://<your-vercel-domain>`).
   - Container CMD runs `alembic upgrade head` automatically before starting `uvicorn`; run `python -m app.seed` once.
2. **Next.js PWA (`web`) on Vercel**:
   - Set Root Directory to `frontend`, set `NEXT_PUBLIC_API_URL=https://<your-api-domain>`, and deploy.
3. **Local Fallback**: `docker compose up --build` starts `db`, `api`, and `web` locally in one command.

## Known Gaps

- **Batch / Expiry & FEFO Dispatch (Stretch c)**: Omitted to keep dispatch and ledger contracts minimal and deterministic; can be added as a `lot_id` column on `stock_ledger` in a future iteration.
- **Partial Invoice Dispatch**: Invoices dispatch in full (`POST /invoices/{id}/dispatch`) rather than partial line splits.
- **Local Verification Note**: Because Docker and PostgreSQL 16 were not installed in the build environment, `docker compose up`, `pytest`, `npm run build`, and Playwright were not executed inside this host environment and should be run via `docker compose up --build` + `pytest` on a Docker-enabled host.
