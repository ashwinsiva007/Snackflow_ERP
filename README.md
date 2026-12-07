<div align="center">

<img src="frontend/public/logo.png" alt="SnackFlow ERP Logo" width="88" />

# SnackFlow ERP — Order-to-Audit System

**Production-grade Order-to-Audit ERP prototype for a South Indian snack manufacturer**  
*Built for the NIT Trichy Winter Internship Engineering Evaluation — prioritizing accounting correctness, append-only inventory traceability, and offline-capable field sales.*

[![Live Web App](https://img.shields.io/badge/Live%20Web-Vercel-000000?style=for-the-badge&logo=vercel)](https://snackflow-erp-silk.vercel.app)
[![Demo Video](https://img.shields.io/badge/Demo%20Video-YouTube-FF0000?style=for-the-badge&logo=youtube)](https://youtu.be/FfAPbg0XEVY)
[![Live API Docs](https://img.shields.io/badge/API%20Docs-Swagger%20UI-009688?style=for-the-badge&logo=fastapi)](https://snackflow-api-7edh.onrender.com/docs)
[![PostgreSQL](https://img.shields.io/badge/Database-Supabase%20Postgres-3ECF8E?style=for-the-badge&logo=supabase)](https://snackflow-api-7edh.onrender.com/health)
[![Tests](https://img.shields.io/badge/Pytest-14%2F14%20Passed-16A34A?style=for-the-badge&logo=pytest)](#-verified-benchmark--valuation-proof)
[![Next.js](https://img.shields.io/badge/Next.js-15.5%20PWA-111827?style=for-the-badge&logo=nextdotjs)](frontend/package.json)

[Live Demo](#-live-hosted-demo) • [Video Walkthrough](https://youtu.be/FfAPbg0XEVY) • [Test Logins](#-evaluator-demo-logins) • [Architecture](#-system-architecture) • [Benchmark & Valuation](#-verified-benchmark--valuation-proof) • [Local Setup](#-quick-start-local-docker) • [Docs](docs/DESIGN.md)

</div>

---

## 📌 Overview

**SnackFlow ERP** models the complete **Order-to-Audit** lifecycle for a Tamil Nadu traditional snack factory (`Murukku 200 g`, scalable across pack sizes via product-family BOMs):

1. **Field Sales (360px Mobile PWA)**: Salesmen capture orders in under a minute with searchable customer selection, `+ / -` quantity steppers, customer-specific price overrides, and **IndexedDB offline queuing** with idempotent `client_uuid` sync.
2. **Inventory & Production Control**: All stock movements flow through a **single append-only `stock_ledger`** (protected by PostgreSQL `UPDATE`/`DELETE` triggers). Production runs compute planned BOM consumption, flag variances strictly above `3%`, track damaged pouches as `PRODUCTION_WASTE`, allocate run overheads, and compute **weighted-average cost per packet**.
3. **GST Invoicing, Dispatch & Collections**: Generates gap-free **April–March Financial Year** invoice numbers (`2026-27/0001`), splits **CGST+SGST** (intra-state Tamil Nadu) vs **IGST** (inter-state Karnataka) with `ROUND_HALF_UP` at invoice-line level, blocks dispatch on stock shortage, reverses cancelled dispatches via `CREDIT_NOTE` ledger rows, renders **GST Tax Invoice PDFs**, and tracks customer **0–30 / 31–60 / 61–90 / 90+ day ageing**.
4. **Audit & Compliance**: Every create/edit/approve/cancel/adjustment writes `before_json` and `after_json` snapshots to `audit_log`, exports **12 financial & GST reports (GSTR-1, GSTR-3B, Margins, Ageing)** in `JSON / CSV / XLSX / PDF`, and verifies zero drift via `GET /audit/reconcile`.

---

## 🌐 Live Hosted Demo

| Component | Platform | Live URL | Notes |
| --- | --- | --- | --- |
| **Web Frontend (PWA)** | Vercel | https://snackflow-erp-silk.vercel.app | Next.js 15.5 App Router + Tailwind + Service Worker |
| **Video Walkthrough (Unlisted)** | YouTube | https://youtu.be/FfAPbg0XEVY | Full Order-to-Audit demo across Salesman PWA, Production, Admin GST Invoicing, Reports & Owner Dashboard |
| **Backend API & Swagger** | Render (Docker) | https://snackflow-api-7edh.onrender.com/docs | FastAPI + SQLAlchemy 2.x + Alembic |
| **API Health Probe** | Render + UptimeRobot | https://snackflow-api-7edh.onrender.com/health | Returns `{"status":"ok","db":"ok"}` (`GET` & `HEAD`) |
| **Database** | Supabase (`ap-south-1`) | Managed PostgreSQL 17 | Migrated, seeded & reconciled (`0` diffs) |

> [!TIP]
> **Always-Warm Monitoring**: A 5-minute UptimeRobot monitor and [GitHub Actions keepalive](.github/workflows/keepalive.yml) ping `/health` continuously so the Render Free instance and Supabase DB stay warm for evaluation.

---

## 🔑 Evaluator Demo Logins

Every role has a one-click prefill card directly on **[https://snackflow-erp-silk.vercel.app/login](https://snackflow-erp-silk.vercel.app/login)**:

| Role | Username | Password | Landing Route | Screen Focus |
| --- | --- | --- | --- | --- |
| **Admin** | `admin` | `admin123` | `/admin/orders` | Order review, stock check, GST invoices, dispatch, payments, masters |
| **Salesman A** | `salesman_a` | `sales123` | `/salesman/new-order` | 360px mobile PWA (`Retailer A` — Tamil Nadu) + offline queue |
| **Salesman B** | `salesman_b` | `sales123` | `/salesman/new-order` | 360px mobile PWA (`Distributor B` — Karnataka) |
| **Production** | `production` | `prod123` | `/production/runs` | Purchases, BOM runs, variance preview, overheads, `EN / தமிழ்` toggle |
| **Accountant** | `accountant` | `acct123` | `/reports` | Read-only 12-report hub (`CSV / XLSX / PDF`), stock ledger, audit log |
| **Owner** | `owner` | `owner123` | `/owner` | Executive KPIs, margins, low-stock & variance alerts, customer ageing |

---

## 🛠 Stack & Why

| Layer | Technology | Engineering Rationale |
| --- | --- | --- |
| **Backend & ORM** | **Python 3.12**, **FastAPI**, **SQLAlchemy 2.x**, **Alembic** | Typed Pydantic v2 validation, clean service layer, versioned schema migrations, auto-generated OpenAPI `/docs`. |
| **Database** | **PostgreSQL 16 / 17** (`NUMERIC`, `JSONB`, Triggers, Views) | Native exact `Decimal` arithmetic, row-level `FOR UPDATE` locks for concurrency-safe stock & FY counters, window-function running balances, DB-level immutability triggers. |
| **Frontend PWA** | **Next.js 15.5 (App Router, TypeScript)**, **Tailwind CSS** | Role-guarded routing, responsive desktop tables + 360px mobile UI, IndexedDB offline catalog & order sync, installable PWA. |
| **Exports & QA** | **ReportLab**, **OpenPyXL**, **pytest**, **Playwright** | Server-side GST PDF invoices, Excel/CSV exports, real PostgreSQL integration test suite (`14/14` passing), and mobile smoke test. |

---

## 🧭 System Architecture

```mermaid
flowchart LR
    S["Field Salesman<br/>(360px PWA + IndexedDB)"] -->|"POST /orders<br/>(client_uuid idempotent)"| API["FastAPI Backend<br/>(RBAC + Decimal Services)"]
    A["Admin / Dispatch"] -->|"Stock Check, Approve,<br/>GST Invoice, Dispatch, Payment"| API
    P["Production Supervisor<br/>(EN / தமிழ் UI)"] -->|"Purchases, BOM Runs,<br/>Overheads, Waste"| API
    AC["Accountant & Owner"] -->|"12 Reports (CSV/XLSX/PDF),<br/>Dashboard, Audit & Reconcile"| API

    API -->|"Append-only IN/OUT<br/>(FOR UPDATE lock)"| SL[("stock_ledger<br/>(Immutable Trigger)")]
    SL -->|"SUM(in) - SUM(out)"| VIEW["stock_balances<br/>(SQL View)"]
    API -->|"Row-locked FY Seq"| FY[("fy_counters<br/>2026-27/0001")]
    API -->|"Before / After JSONB"| AL[("audit_log<br/>(Immutable Trigger)")]
```

### Core Engineering Guarantees

- **Zero Floats**: All monetary amounts (`NUMERIC(14,2)`), unit rates (`NUMERIC(14,4)`), and quantities (`NUMERIC(14,3)`) use Python `Decimal` exclusively (`ROUND_HALF_UP` at invoice-line level).
- **Single Source of Truth**: Stock balances are **never** stored or overwritten; they are derived live from `stock_ledger` via the `stock_balances` SQL view and `SUM() OVER (...)` window queries.
- **Database-Enforced Immutability**: PostgreSQL `BEFORE UPDATE OR DELETE` triggers (`prevent_append_only_mutation()`) block mutations on both `stock_ledger` and `audit_log`.
- **Concurrency-Safe FY Numbering**: `fy_counters` uses `SELECT ... FOR UPDATE` inside the invoice transaction so `2026-27/0001` (invoices) and `CN/2026-27/0001` (credit notes) stay sequential and gap-free across rollbacks.
- **Family BOM Scaling**: `boms.product_family` + `items.pack_size_factor` allow adding new pack sizes (e.g., `Murukku 500 g` with `pack_size_factor = 2.5`) with **zero code changes** (verified by automated test).

---

## 📊 Verified Benchmark & Valuation Proof

Every number below is verified by our real-PostgreSQL integration suite (`pytest`: **14 / 14 passed** against Supabase `snackflow_test`) and `python -m app.reconcile` (**0 differences**).

| Scenario Step | Expected Benchmark | Verified System Result |
| --- | --- | --- |
| **Purchase**: `60 kg` Flour @ `₹45.00` (after opening `100 kg @ ₹42`) | Weighted avg `₹43.1250/kg` | `43.1250` (`(4200 + 2700) / 160`) |
| **Production Run**: `1` batch Murukku 200 g (`40` flour, `10.5` oil, `1.2` spice, `188` out, `6` damaged pouches, `9` cartons) | Yield `-6%` (flagged), Oil `+5%` (flagged), Cartons `-10%` (flagged), Pouches `-3%` (not flagged) | Yield `-6.0000%` ✅, Oil `+5.0000%` ✅, Carton `-10.0000%` ✅, Pouch `-3.0000%` (strictly `> 3%` rule) ✅ |
| **Closing Stock (Post-Run)** | Flour `120`, Oil `19.5`, Spice `3.8`, Pouches `306`, Cartons `21`, FG `238` | `120.000`, `19.500`, `3.800`, `306.000`, `21.000`, `238.000` |
| **Overheads & Cost / Packet**: Labour `₹1,200` + Gas `₹600` | Total `₹5,855.00` -> `₹31.14 / packet` | `5855.00 / 188 = ₹31.14` (`₹18.86` margin vs `₹50.00`) |
| **Retailer A (Tamil Nadu, `150` pkts)** | Taxable `₹7,500` + CGST `₹187.50` + SGST `₹187.50` = `₹7,875.00`; FG after dispatch `88` | Invoice `2026-27/0001` = `₹7,875.00`; FG closing = `88.000` |
| **Distributor B (Karnataka, `120` pkts)** | Shortage `32` (`120 - 88`), **IGST** `₹300` (`₹6,300` total), dispatch blocked | `"Shortage of 32 packets"`, IGST `₹300.00`, dispatch returns `409` |
| **Payment**: `₹4,000` from Retailer A | Outstanding `₹3,875.00` | `₹3,875.00` (`0–30d` ageing bucket) |

### Valuation & Overhead Allocation Reasoning

- **Weighted-Average vs FIFO**: Purchasing `60 kg @ ₹45.00` on top of opening `100 kg @ ₹42.00` produces a weighted-average rate of **`₹43.1250/kg`**, yielding a flour consumption cost of `40 × 43.125 = ₹1,725.00`. Under **FIFO**, those `40 kg` would consume the opening layer at `₹42.00/kg` (`₹1,680.00`), understating current margin by `₹45` on the batch when raw material prices rise. Weighted-average immediately reflects input inflation in unit costing.
- **Overhead Allocation Rule**: All run-level overheads (`LABOUR ₹1,200 + GAS_POWER ₹600 = ₹1,800`) are allocated 100% to that run's **good salable output** (`188` packets), yielding `(₹3,435 raw + ₹620 packaging + ₹1,800 overhead) / 188 = ₹31.14` per good packet (`₹18.86` gross margin per packet at `₹50.00` selling price).

---

## ✅ Feature Matrix (Must / Should / Stretch)

| Tier | Implemented Capabilities |
| --- | --- |
| **Must** | `Decimal`-only SQLAlchemy/Pydantic types, append-only `stock_ledger` + `stock_balances` view + immutability triggers, unit conversions (`kg↔g`, `L↔ml`, `carton↔packet`), JWT RBAC (`require_roles`), purchases, BOM production runs + variance flags + cost/packet, idempotent orders (`client_uuid`), live stock check + admin edit/approve/reject/hold, GST invoices (`CGST+SGST` vs `IGST`, FY `2026-27/0001`), dispatch negative-stock guard, credit note reversal (`CN/...`), payments + ageing, `audit_log`. |
| **Should** | ReportLab GST Tax Invoice PDF + `wa.me` WhatsApp & `mailto:` share links, **12 Reports** (`sales-register`, `sales-by-customer`, `sales-by-product`, `gst-gstr1`, `gst-gstr3b`, `purchase-register`, `stock-summary`, `stock-ledger`, `production`, `payments`, `outstanding-ageing`, `product-margins`) exportable in `JSON / CSV / XLSX / PDF`, Owner Dashboard, `GET /audit/reconcile` & CLI, [DESIGN.md](docs/DESIGN.md), [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md), Playwright mobile test. |
| **Stretch** | **(a) Offline PWA Order Capture**: Service worker shell cache ([sw.js](frontend/public/sw.js)), IndexedDB catalog cache & offline order queue ([offlineDb.ts](frontend/src/lib/offlineDb.ts)) with `Pending Sync` badge & auto-sync.<br>**(b) Low-Stock Reorder Alerts**: `reorder_level` badges on Inventory & Owner Dashboard.<br>**(d) Tamil Production UI**: Instant `EN / தமிழ்` toggle on Production screens ([i18nProd.ts](frontend/src/lib/i18nProd.ts)). |

---

## 📁 Repository Layout & Documentation

```text
SnackFlow ERP/
├── backend/
│   ├── alembic/versions/        # 0001_initial_schema.py, 0002_phase2_sales_payments.py
│   ├── app/
│   │   ├── api/routes/          # auth, masters, purchases, production, stock, orders, invoices, payments, reports, dashboard, audit
│   │   ├── core/                # config, database, decimal_utils, security
│   │   ├── models/              # SQLAlchemy 2.x ORM models & enums
│   │   ├── schemas/             # Pydantic v2 Decimal schemas
│   │   ├── services/            # ledger, units, gst, invoices, orders, production, purchases, payments, pdf, exports, reports, audit
│   │   ├── seed.py              # Idempotent seed CLI (`python -m app.seed`)
│   │   └── reconcile.py         # Ledger & invoice reconciliation CLI (`python -m app.reconcile`)
│   └── tests/                   # 14 real-Postgres unit, RBAC, GST, credit note & benchmark tests
├── frontend/
│   ├── public/                  # manifest.webmanifest, sw.js, custom logo PNGs & favicon.ico
│   ├── src/app/                 # login, salesman/*, admin/*, production/*, inventory, reports, owner, audit
│   └── tests/salesman.spec.ts   # Playwright 360px mobile salesman E2E smoke test
├── docs/
│   ├── DESIGN.md                # 2-page technical design + Mermaid ER diagram
│   └── DEMO_SCRIPT.md           # 8-minute scene-by-scene evaluator walkthrough
└── docker-compose.yml           # One-command db (Postgres 16) + api (FastAPI) + web (Next.js)
```

---

## 🚀 Quick Start (Local Docker)

```bash
# 1. Start PostgreSQL 16, FastAPI (auto-runs Alembic migrations), and Next.js PWA
docker compose up --build -d

# 2. Seed baseline Tamil Nadu factory data (idempotent)
docker compose exec api python -m app.seed

# 3. Run the 14-test PostgreSQL integration & benchmark suite
docker compose exec api pytest

# 4. Run ledger & invoice reconciliation check
docker compose exec api python -m app.reconcile
```

- **Local Web**: `http://localhost:3000`
- **Local API Docs**: `http://localhost:8000/docs`
- **Playwright Mobile E2E** (with stack running): `cd frontend && npm run test:e2e`

---

## 📝 Key Assumptions & Known Gaps

- **HSN & GST**: `Murukku 200 g` is mapped to HSN `19059090` (Indian GST Chapter 1905 for traditional savoury snacks) at `5.00%` GST.
- **Carton & Pouch Accounting**: Physical cartons used (`9`) are recorded directly rather than rounding `188 / 20 = 9.4`; damaged pouches (`6`) are posted as `PRODUCTION_WASTE` and summed with good pouches (`188`) for total consumption (`194`, `-3.0000%` vs `200`, unflagged under strict `> 3%`).
- **Known Gaps**:
  - **Batch / Expiry & FEFO Dispatch (Stretch c)**: Omitted to keep dispatch and `stock_ledger` contracts minimal; extensible via a `lot_id` foreign key on `stock_ledger`.
  - **Partial Invoice Dispatch**: Invoices dispatch in full per document (`POST /invoices/{id}/dispatch`) rather than multi-shipment partial splits.
  - **Playwright E2E Execution**: [salesman.spec.ts](frontend/tests/salesman.spec.ts) is authored and ready; backend integration (`14/14` pytest against Supabase PostgreSQL), `reconcile` (`0` diffs), `next build`, and live Vercel/Render end-to-end login were executed and verified.
