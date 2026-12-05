from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import ItemType
from app.models.masters import Item, Unit
from tests.conftest import auth_headers


def test_rbac_enforcement(client: TestClient) -> None:
    acct_headers = auth_headers(client, "accountant", "acct123")
    owner_headers = auth_headers(client, "owner", "owner123")
    sales_a_headers = auth_headers(client, "salesman_a", "sales123")
    admin_headers = auth_headers(client, "admin", "admin123")

    # Accountant & Owner are read-only
    assert client.get("/stock/summary", headers=acct_headers).status_code == 200
    assert client.get("/stock/summary", headers=owner_headers).status_code == 200
    assert (
        client.post(
            "/purchases",
            headers=acct_headers,
            json={"supplier_id": 1, "lines": [{"item_id": 1, "qty": "10", "rate": "40"}]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/masters/units",
            headers=owner_headers,
            json={"code": "box", "name": "Box"},
        ).status_code
        == 403
    )

    # Admin can create unit
    assert (
        client.post(
            "/masters/units",
            headers=admin_headers,
            json={"code": "box", "name": "Box"},
        ).status_code
        == 201
    )

    # Salesman A sees only own assigned customer (Retailer A), not Distributor B
    cust_resp = client.get("/masters/customers", headers=sales_a_headers)
    assert cust_resp.status_code == 200
    names = [c["name"] for c in cust_resp.json()]
    assert names == ["Retailer A"]


def test_product_family_bom_supports_500g_pack_without_code_change(
    client: TestClient, db: Session
) -> None:
    """
    Adding a 500 g Murukku FINISHED item sharing product_family='MURUKKU' with
    pack_size_factor=2.5 (500g / 200g) works using the existing Murukku BOM.
    """
    admin_headers = auth_headers(client, "admin", "admin123")
    prod_headers = auth_headers(client, "production", "prod123")

    packet_unit = db.scalar(select(Unit).where(Unit.code == "packet"))
    flour = db.scalar(select(Item).where(Item.sku == "RAW-FLOUR"))
    oil = db.scalar(select(Item).where(Item.sku == "RAW-OIL"))
    spice = db.scalar(select(Item).where(Item.sku == "RAW-SPICE"))
    assert all([packet_unit, flour, oil, spice])

    create_item_resp = client.post(
        "/masters/items",
        headers=admin_headers,
        json={
            "sku": "FIN-MURUKKU-500G",
            "name": "Murukku 500 g",
            "item_type": ItemType.FINISHED.value,
            "base_unit_id": packet_unit.id,
            "hsn_code": "19059090",
            "gst_percent": "5.00",
            "selling_price": "120.00",
            "product_family": "MURUKKU",
            "pack_size_factor": "2.500000",
        },
    )
    assert create_item_resp.status_code == 201, create_item_resp.text
    item_500g_id = create_item_resp.json()["id"]

    # 1 batch of dough yields 200 / 2.5 = 80 packets of 500 g
    run_resp = client.post(
        "/production-runs",
        headers=prod_headers,
        json={
            "product_id": item_500g_id,
            "batches": "1",
            "inputs": [
                {"item_id": flour.id, "qty": "40", "unit": "kg"},
                {"item_id": oil.id, "qty": "10", "unit": "L"},
                {"item_id": spice.id, "qty": "1.2", "unit": "kg"},
            ],
            "actual_output": "80",
            "damaged_pouches": "0",
            "cartons_used": "4",
        },
    )
    assert run_resp.status_code == 201, run_resp.text
    run_data = run_resp.json()
    assert Decimal(run_data["expected_output"]) == Decimal("80.000")
    assert Decimal(run_data["yield_variance_pct"]) == Decimal("0.0000")
    assert run_data["yield_flagged"] is False
