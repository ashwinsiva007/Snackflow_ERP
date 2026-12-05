# SnackFlow ERP — Order-to-Audit System

Prototype Order-to-Audit ERP for a small South Indian snack manufacturer (Phase 1: Core Schema, Append-Only Stock Ledger, Auth & Masters, Purchases, Production Runs & Costing, Stock Reports, Seed & Postgres Tests).

## Quick Start

```bash
docker compose up --build
```

Run seed data:
```bash
docker compose exec api python -m app.seed
```

Run tests:
```bash
docker compose exec api pytest
```
