from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import CostType, OrderStatus, PaymentMode, SupplyType
from app.models.masters import Customer, Item, Supplier
from tests.conftest import auth_headers


def test_full_phase2_benchmark_end_to_end(client: TestClient, db: Session) -> None:
    """
    Full section 5 Order-to-Audit benchmark from a fresh seed:
    1. Purchase 60 kg flour @ 45
    2. Production run (1 batch Murukku 200 g): flour 40, oil 10.5, spice 1.2, output 188,
       6 pouches damaged, 9 cartons; add labour 1200 + gas/power 600
    3. Retailer A (TN) orders 150 packets -> approved -> invoiced (7500 + 187.50 CGST + 187.50 SGST = 7875)
       -> dispatched (finished goods 238 -> 88)
    4. Distributor B (KA) orders 120 packets -> stock check shows Shortage of 32 packets ->
       if invoiced uses IGST (6000 + 300 IGST = 6300); dispatch rejected (no negative stock)
    5. Payment of 4000 from Retailer A -> outstanding 3875.00
    6. Reports & exports (JSON, CSV, XLSX, PDF) + Invoice PDF + Share links + Owner dashboard + Reconcile
    """
    admin_headers = auth_headers(client, "admin", "admin123")
    prod_headers = auth_headers(client, "production", "prod123")
    acct_headers = auth_headers(client, "accountant", "acct123")
    owner_headers = auth_headers(client, "owner", "owner123")
    sales_a_headers = auth_headers(client, "salesman_a", "sales123")
    sales_b_headers = auth_headers(client, "salesman_b", "sales123")

    flour = db.scalar(select(Item).where(Item.sku == "RAW-FLOUR"))
    oil = db.scalar(select(Item).where(Item.sku == "RAW-OIL"))
    spice = db.scalar(select(Item).where(Item.sku == "RAW-SPICE"))
    pouch = db.scalar(select(Item).where(Item.sku == "PKG-POUCH-200G"))
    carton = db.scalar(select(Item).where(Item.sku == "PKG-CARTON"))
    murukku = db.scalar(select(Item).where(Item.sku == "FIN-MURUKKU-200G"))
    retailer_a = db.scalar(select(Customer).where(Customer.name == "Retailer A"))
    distributor_b = db.scalar(select(Customer).where(Customer.name == "Distributor B"))
    supplier = db.scalar(select(Supplier).limit(1))
    assert all([flour, oil, spice, pouch, carton, murukku, retailer_a, distributor_b, supplier])

    # 1. Purchase 60 kg flour @ 45
    assert (
        client.post(
            "/purchases",
            headers=prod_headers,
            json={
                "supplier_id": supplier.id,
                "lines": [{"item_id": flour.id, "qty": "60", "unit": "kg", "rate": "45.00"}],
            },
        ).status_code
        == 201
    )

    # 2. Production run + overheads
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
    assert run_resp.status_code == 201
    run_data = run_resp.json()
    run_id = run_data["id"]

    assert Decimal(run_data["yield_variance_pct"]) == Decimal("-6.0000")
    assert run_data["yield_flagged"] is True
    oil_line = [c for c in run_data["consumptions"] if c["item_id"] == oil.id][0]
    assert Decimal(oil_line["variance_pct"]) == Decimal("5.0000")
    assert oil_line["flagged"] is True

    assert (
        client.post(
            f"/production-runs/{run_id}/costs",
            headers=prod_headers,
            json={"cost_type": CostType.LABOUR.value, "amount": "1200.00"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/production-runs/{run_id}/costs",
            headers=prod_headers,
            json={"cost_type": CostType.GAS_POWER.value, "amount": "600.00"},
        ).status_code
        == 201
    )

    cost_summary = client.get(
        f"/production-runs/{run_id}/cost-summary", headers=prod_headers
    ).json()
    assert Decimal(cost_summary["total_cost"]) == Decimal("5855.00")
    assert Decimal(cost_summary["cost_per_good_packet"]) == Decimal("31.14")

    # Stock balances before dispatch
    stock_before = {
        x["item_id"]: Decimal(x["closing"])
        for x in client.get("/stock/summary", headers=acct_headers).json()["items"]
    }
    assert stock_before[flour.id] == Decimal("120.000")
    assert stock_before[oil.id] == Decimal("19.500")
    assert stock_before[pouch.id] == Decimal("306.000")
    assert stock_before[murukku.id] == Decimal("238.000")

    # 3. Retailer A (TN) orders 150 packets
    ord_a = client.post(
        "/orders",
        headers=sales_a_headers,
        json={
            "customer_id": retailer_a.id,
            "client_uuid": "bench-retailer-a-001",
            "lines": [{"item_id": murukku.id, "qty": "150", "unit": "packet"}],
        },
    ).json()
    assert Decimal(ord_a["total_amount"]) == Decimal("7500.00")

    # Approve & raise GST invoice in FY 2026-27
    assert (
        client.post(
            f"/orders/{ord_a['id']}/approve",
            headers=admin_headers,
            json={"generate_invoice": True, "invoice_date": "2026-12-05"},
        ).status_code
        == 200
    )

    inv_a = [
        i for i in client.get("/invoices", headers=admin_headers).json()
        if i["order_id"] == ord_a["id"]
    ][0]
    assert inv_a["invoice_number"] == "2026-27/0001"
    assert inv_a["supply_type"] == SupplyType.INTRA_STATE.value
    assert Decimal(inv_a["taxable_total"]) == Decimal("7500.00")
    assert Decimal(inv_a["cgst_total"]) == Decimal("187.50")
    assert Decimal(inv_a["sgst_total"]) == Decimal("187.50")
    assert Decimal(inv_a["igst_total"]) == Decimal("0.00")
    assert Decimal(inv_a["grand_total"]) == Decimal("7875.00")

    # Dispatch Retailer A -> finished goods 238 -> 88
    assert (
        client.post(
            f"/invoices/{inv_a['id']}/dispatch",
            headers=prod_headers,
            json={"dispatch_date": "2026-12-05"},
        ).status_code
        == 201
    )
    stock_after_a = {
        x["item_id"]: Decimal(x["closing"])
        for x in client.get("/stock/summary", headers=acct_headers).json()["items"]
    }
    assert stock_after_a[murukku.id] == Decimal("88.000")

    # 4. Distributor B (KA) orders 120 packets -> shortage of 32 packets (120 - 88)
    ord_b = client.post(
        "/orders",
        headers=sales_b_headers,
        json={
            "customer_id": distributor_b.id,
            "client_uuid": "bench-dist-b-001",
            "lines": [{"item_id": murukku.id, "qty": "120", "unit": "packet"}],
        },
    ).json()

    chk_b = client.get(
        f"/orders/{ord_b['id']}/stock-check", headers=admin_headers
    ).json()
    assert chk_b["all_sufficient"] is False
    assert Decimal(chk_b["lines"][0]["shortage_qty"]) == Decimal("32.000")
    assert chk_b["lines"][0]["message"] == "Shortage of 32 packets"

    # Admin can hold as PENDING_PRODUCTION, then approve & invoice (IGST), while dispatch is rejected
    hold_resp = client.post(
        f"/orders/{ord_b['id']}/hold",
        headers=admin_headers,
        json={"reason": "Waiting for next production batch"},
    )
    assert hold_resp.status_code == 200
    assert hold_resp.json()["status"] == OrderStatus.PENDING_PRODUCTION.value

    assert (
        client.post(
            f"/orders/{ord_b['id']}/approve",
            headers=admin_headers,
            json={"generate_invoice": True, "invoice_date": "2026-12-05"},
        ).status_code
        == 200
    )
    inv_b = [
        i for i in client.get("/invoices", headers=admin_headers).json()
        if i["order_id"] == ord_b["id"]
    ][0]
    assert inv_b["invoice_number"] == "2026-27/0002"
    assert inv_b["supply_type"] == SupplyType.INTER_STATE.value
    assert Decimal(inv_b["taxable_total"]) == Decimal("6000.00")
    assert Decimal(inv_b["cgst_total"]) == Decimal("0.00")
    assert Decimal(inv_b["sgst_total"]) == Decimal("0.00")
    assert Decimal(inv_b["igst_total"]) == Decimal("300.00")
    assert Decimal(inv_b["grand_total"]) == Decimal("6300.00")

    # Dispatching Distributor B must fail (insufficient stock: 88 < 120)
    assert (
        client.post(
            f"/invoices/{inv_b['id']}/dispatch", headers=prod_headers, json={}
        ).status_code
        == 409
    )

    # 5. Payment of 4000 from Retailer A -> outstanding 3875.00
    pay_resp = client.post(
        "/payments",
        headers=admin_headers,
        json={
            "customer_id": retailer_a.id,
            "amount": "4000.00",
            "payment_date": "2026-12-05",
            "mode": PaymentMode.UPI.value,
            "reference": "UPI-REF-9911",
            "invoice_id": inv_a["id"],
        },
    )
    assert pay_resp.status_code == 201

    out_a = client.get(
        f"/payments/outstanding?customer_id={retailer_a.id}&as_of=2026-12-05",
        headers=acct_headers,
    ).json()
    assert Decimal(out_a["total_outstanding"]) == Decimal("3875.00")

    # 6. Invoice PDF, Share links, Reports & Exports, Owner Dashboard, Reconcile
    pdf_resp = client.get(f"/invoices/{inv_a['id']}/pdf", headers=acct_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")

    share_resp = client.get(f"/invoices/{inv_a['id']}/share-links", headers=sales_a_headers)
    assert share_resp.status_code == 200
    assert "https://wa.me/?text=" in share_resp.json()["whatsapp_link"]
    assert "mailto:?" in share_resp.json()["mailto_link"]

    margins = client.get("/reports/product-margins", headers=owner_headers).json()
    murukku_margin = [m for m in margins["rows"] if m["sku"] == "FIN-MURUKKU-200G"][0]
    assert Decimal(murukku_margin["cost_per_packet"]) == Decimal("31.14")
    assert Decimal(murukku_margin["selling_price"]) == Decimal("50.00")
    assert Decimal(murukku_margin["margin_per_packet"]) == Decimal("18.86")

    for path in (
        "/reports/sales-register",
        "/reports/sales-by-customer",
        "/reports/sales-by-product",
        "/reports/gst-gstr1",
        "/reports/gst-gstr3b",
        "/reports/purchase-register",
        "/reports/stock-summary",
        "/reports/stock-ledger",
        "/reports/production",
        "/reports/payments",
        "/reports/outstanding-ageing",
        "/reports/product-margins",
    ):
        r_json = client.get(path, headers=acct_headers)
        assert r_json.status_code == 200, path
        assert len(r_json.json()["rows"]) >= 1, path

    # Export formats (CSV, XLSX, PDF)
    csv_r = client.get("/reports/sales-register?format=csv", headers=acct_headers)
    assert csv_r.status_code == 200
    assert "2026-27/0001" in csv_r.text

    xlsx_r = client.get("/reports/sales-register?format=xlsx", headers=acct_headers)
    assert xlsx_r.status_code == 200
    assert xlsx_r.content[:2] == b"PK"

    rep_pdf = client.get("/reports/gst-gstr1?format=pdf", headers=acct_headers)
    assert rep_pdf.status_code == 200
    assert rep_pdf.content.startswith(b"%PDF")

    dash = client.get("/dashboard/owner", headers=owner_headers).json()
    assert dash["today_orders"]["count"] == 2
    assert len(dash["variance_alerts"]) == 1
    assert Decimal(dash["total_outstanding_dues"]) == Decimal("10175.00")  # 3875 + 6300

    rec = client.get("/audit/reconcile", headers=acct_headers).json()
    assert rec["status"] == "ok"
    assert rec["difference_count"] == 0
