from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import AuditLog
from app.models.enums import CostType
from app.models.masters import Item, Supplier
from app.services.production import _compute_variance_pct, _is_flagged
from tests.conftest import auth_headers


def test_variance_calculation_and_strict_tolerance_rule() -> None:
    tol = Decimal("3.000")
    # +5% -> flagged
    v_oil = _compute_variance_pct(Decimal("10.5"), Decimal("10"))
    assert v_oil == Decimal("5.0000")
    assert _is_flagged(v_oil, tol) is True

    # -3% -> NOT flagged (strictly greater than tolerance)
    v_pouch = _compute_variance_pct(Decimal("194"), Decimal("200"))
    assert v_pouch == Decimal("-3.0000")
    assert _is_flagged(v_pouch, tol) is False

    # -10% -> flagged
    v_carton = _compute_variance_pct(Decimal("9"), Decimal("10"))
    assert v_carton == Decimal("-10.0000")
    assert _is_flagged(v_carton, tol) is True


def test_production_benchmark_end_to_end(client: TestClient, db: Session) -> None:
    """
    Benchmark scenario:
    1. Purchase 60 kg flour @ 45 -> weighted avg 43.125
    2. Production run (1 batch Murukku 200 g):
       - flour 40 kg, oil 10.5 L, spice 1.2 kg, output 188, 6 pouches damaged, 9 cartons
    3. Verify closing balances, variances & flags, and cost summary = 5855 / 188 = 31.14.
    """
    prod_headers = auth_headers(client, "production", "prod123")

    flour = db.scalar(select(Item).where(Item.sku == "RAW-FLOUR"))
    oil = db.scalar(select(Item).where(Item.sku == "RAW-OIL"))
    spice = db.scalar(select(Item).where(Item.sku == "RAW-SPICE"))
    pouch = db.scalar(select(Item).where(Item.sku == "PKG-POUCH-200G"))
    carton = db.scalar(select(Item).where(Item.sku == "PKG-CARTON"))
    murukku = db.scalar(select(Item).where(Item.sku == "FIN-MURUKKU-200G"))
    supplier = db.scalar(select(Supplier).limit(1))
    assert all([flour, oil, spice, pouch, carton, murukku, supplier])

    # 1. Purchase 60 kg flour @ 45
    pur_resp = client.post(
        "/purchases",
        headers=prod_headers,
        json={
            "supplier_id": supplier.id,
            "lines": [
                {"item_id": flour.id, "qty": "60", "unit": "kg", "rate": "45.00"}
            ],
        },
    )
    assert pur_resp.status_code == 201, pur_resp.text

    # 2. Post production run
    run_resp = client.post(
        "/production-runs",
        headers=prod_headers,
        json={
            "product_id": murukku.id,
            "batches": "1",
            "inputs": [
                {"item_id": flour.id, "qty": "40", "unit": "kg"},
                {"item_id": oil.id, "qty": "10.5", "unit": "L"},
                {"item_id": spice.id, "qty": "1.2", "unit": "kg"},
            ],
            "actual_output": "188",
            "damaged_pouches": "6",
            "cartons_used": "9",
        },
    )
    assert run_resp.status_code == 201, run_resp.text
    run_data = run_resp.json()
    run_id = run_data["id"]

    # Yield variance = (188 - 200)/200 = -6% -> flagged
    assert Decimal(run_data["expected_output"]) == Decimal("200.000")
    assert Decimal(run_data["actual_output"]) == Decimal("188.000")
    assert Decimal(run_data["yield_variance_pct"]) == Decimal("-6.0000")
    assert run_data["yield_flagged"] is True

    by_item = {c["item_id"]: c for c in run_data["consumptions"]}
    # Flour: 40 vs 40 -> 0%, not flagged
    assert Decimal(by_item[flour.id]["variance_pct"]) == Decimal("0.0000")
    assert by_item[flour.id]["flagged"] is False
    assert Decimal(by_item[flour.id]["unit_cost"]) == Decimal("43.1250")

    # Oil: 10.5 vs 10 -> +5% -> flagged
    assert Decimal(by_item[oil.id]["variance_pct"]) == Decimal("5.0000")
    assert by_item[oil.id]["flagged"] is True

    # Spice: 1.2 vs 1.2 -> 0%, not flagged
    assert Decimal(by_item[spice.id]["variance_pct"]) == Decimal("0.0000")
    assert by_item[spice.id]["flagged"] is False

    # Pouches: 188 + 6 = 194 vs 200 -> -3% -> NOT flagged (strictly > 3%)
    assert Decimal(by_item[pouch.id]["actual_qty"]) == Decimal("194.000")
    assert Decimal(by_item[pouch.id]["variance_pct"]) == Decimal("-3.0000")
    assert by_item[pouch.id]["flagged"] is False

    # Cartons: 9 vs 10 -> -10% -> flagged
    assert Decimal(by_item[carton.id]["actual_qty"]) == Decimal("9.000")
    assert Decimal(by_item[carton.id]["variance_pct"]) == Decimal("-10.0000")
    assert by_item[carton.id]["flagged"] is True

    # 3. Verify closing stock balances via /stock/summary
    stock_resp = client.get("/stock/summary", headers=prod_headers)
    assert stock_resp.status_code == 200, stock_resp.text
    stock_by_id = {x["item_id"]: x for x in stock_resp.json()["items"]}

    assert Decimal(stock_by_id[flour.id]["closing"]) == Decimal("120.000")
    assert Decimal(stock_by_id[oil.id]["closing"]) == Decimal("19.500")
    assert Decimal(stock_by_id[spice.id]["closing"]) == Decimal("3.800")
    assert Decimal(stock_by_id[pouch.id]["closing"]) == Decimal("306.000")
    assert Decimal(stock_by_id[carton.id]["closing"]) == Decimal("21.000")
    assert Decimal(stock_by_id[murukku.id]["closing"]) == Decimal("238.000")

    # 4. Add overheads: labour 1200 + gas 600 = 1800
    c1 = client.post(
        f"/production-runs/{run_id}/costs",
        headers=prod_headers,
        json={"cost_type": CostType.LABOUR.value, "amount": "1200.00"},
    )
    assert c1.status_code == 201, c1.text
    c2 = client.post(
        f"/production-runs/{run_id}/costs",
        headers=prod_headers,
        json={"cost_type": CostType.GAS_POWER.value, "amount": "600.00"},
    )
    assert c2.status_code == 201, c2.text

    # 5. Cost summary check: 5855 / 188 = 31.14
    summary_resp = client.get(
        f"/production-runs/{run_id}/cost-summary", headers=prod_headers
    )
    assert summary_resp.status_code == 200, summary_resp.text
    summary = summary_resp.json()

    assert Decimal(summary["raw_material_cost"]) == Decimal("3435.00")
    assert Decimal(summary["packaging_cost"]) == Decimal("620.00")
    assert Decimal(summary["overhead_cost"]) == Decimal("1800.00")
    assert Decimal(summary["total_cost"]) == Decimal("5855.00")
    assert Decimal(summary["cost_per_good_packet"]) == Decimal("31.14")

    # Audit logs recorded for production_run CREATE and ADD_COST
    audits = list(
        db.scalars(
            select(AuditLog).where(
                AuditLog.entity == "production_run", AuditLog.entity_id == run_id
            )
        )
    )
    actions = {a.action for a in audits}
    assert {"CREATE", "ADD_COST"}.issubset(actions)
