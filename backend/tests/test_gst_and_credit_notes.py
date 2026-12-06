from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import InvoiceStatus, LedgerSourceType, OrderStatus
from app.models.masters import Customer, Item
from app.models.transactions import StockLedger
from app.services.gst import amount_in_words_inr, calculate_gst_line, get_financial_year
from app.services.ledger import get_balance
from tests.conftest import auth_headers


def test_gst_line_maths_and_round_half_up() -> None:
    # Intra-state: 150 x 50 @ 5% -> 7500.00 + 187.50 CGST + 187.50 SGST = 7875.00
    intra = calculate_gst_line(
        qty=Decimal("150"),
        rate=Decimal("50.00"),
        gst_percent=Decimal("5.00"),
        is_intra_state=True,
    )
    assert intra.taxable_value == Decimal("7500.00")
    assert intra.cgst_amount == Decimal("187.50")
    assert intra.sgst_amount == Decimal("187.50")
    assert intra.igst_amount == Decimal("0.00")
    assert intra.line_total == Decimal("7875.00")

    # Half-up check: taxable 40.60 @ 5% -> half = 2.5% -> 40.60 * 0.025 = 1.015 -> 1.02
    odd = calculate_gst_line(
        qty=Decimal("1"),
        rate=Decimal("40.60"),
        gst_percent=Decimal("5.00"),
        is_intra_state=True,
    )
    assert odd.cgst_amount == Decimal("1.02")
    assert odd.sgst_amount == Decimal("1.02")
    assert odd.line_total == Decimal("42.64")

    # Inter-state: IGST only
    inter = calculate_gst_line(
        qty=Decimal("120"),
        rate=Decimal("50.00"),
        gst_percent=Decimal("5.00"),
        is_intra_state=False,
    )
    assert inter.cgst_amount == Decimal("0.00")
    assert inter.sgst_amount == Decimal("0.00")
    assert inter.igst_amount == Decimal("300.00")
    assert inter.line_total == Decimal("6300.00")

    assert "Seven Thousand Eight Hundred Seventy Five" in amount_in_words_inr(Decimal("7875.00"))


def test_fy_boundary_invoice_numbering(client: TestClient, db: Session) -> None:
    assert get_financial_year(date(2026, 3, 31)) == "2025-26"
    assert get_financial_year(date(2026, 4, 1)) == "2026-27"
    assert get_financial_year(date(2027, 3, 31)) == "2026-27"
    assert get_financial_year(date(2027, 4, 1)) == "2027-28"

    admin_headers = auth_headers(client, "admin", "admin123")
    sales_a_headers = auth_headers(client, "salesman_a", "sales123")
    retailer_a = db.scalar(select(Customer).where(Customer.name == "Retailer A"))
    murukku = db.scalar(select(Item).where(Item.sku == "FIN-MURUKKU-200G"))
    assert retailer_a and murukku

    dates_and_expected = [
        ("2026-03-31", "2025-26/0001"),
        ("2026-04-01", "2026-27/0001"),
        ("2027-03-31", "2026-27/0002"),
        ("2027-04-01", "2027-28/0001"),
    ]

    for idx, (inv_date, expected_num) in enumerate(dates_and_expected):
        ord_resp = client.post(
            "/orders",
            headers=sales_a_headers,
            json={
                "customer_id": retailer_a.id,
                "client_uuid": f"fy-test-{idx}",
                "lines": [{"item_id": murukku.id, "qty": "5"}],
            },
        )
        assert ord_resp.status_code == 201
        order_id = ord_resp.json()["id"]

        app_resp = client.post(
            f"/orders/{order_id}/approve",
            headers=admin_headers,
            json={"generate_invoice": True, "invoice_date": inv_date},
        )
        assert app_resp.status_code == 200

        inv_list = client.get("/invoices", headers=admin_headers).json()
        matching = [i for i in inv_list if i["order_id"] == order_id]
        assert len(matching) == 1
        assert matching[0]["invoice_number"] == expected_num


def test_order_idempotency_and_salesman_isolation(client: TestClient, db: Session) -> None:
    sales_a = auth_headers(client, "salesman_a", "sales123")
    sales_b = auth_headers(client, "salesman_b", "sales123")
    retailer_a = db.scalar(select(Customer).where(Customer.name == "Retailer A"))
    murukku = db.scalar(select(Item).where(Item.sku == "FIN-MURUKKU-200G"))
    assert retailer_a and murukku

    payload = {
        "customer_id": retailer_a.id,
        "client_uuid": "offline-sync-uuid-001",
        "lines": [{"item_id": murukku.id, "qty": "10"}],
    }
    r1 = client.post("/orders", headers=sales_a, json=payload)
    r2 = client.post("/orders", headers=sales_a, json=payload)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]
    assert r1.json()["order_number"] == r2.json()["order_number"]

    # Salesman B cannot see Salesman A's order
    assert client.get(f"/orders/{r1.json()['id']}", headers=sales_b).status_code == 403
    assert len(client.get("/orders", headers=sales_b).json()) == 0


def test_credit_note_reversal_on_dispatched_invoice(
    client: TestClient, db: Session
) -> None:
    admin_headers = auth_headers(client, "admin", "admin123")
    sales_a = auth_headers(client, "salesman_a", "sales123")
    retailer_a = db.scalar(select(Customer).where(Customer.name == "Retailer A"))
    murukku = db.scalar(select(Item).where(Item.sku == "FIN-MURUKKU-200G"))
    assert retailer_a and murukku

    initial_bal = get_balance(db, murukku.id)
    assert initial_bal == Decimal("50.000")

    order = client.post(
        "/orders",
        headers=sales_a,
        json={
            "customer_id": retailer_a.id,
            "lines": [{"item_id": murukku.id, "qty": "20"}],
        },
    ).json()

    client.post(
        f"/orders/{order['id']}/approve",
        headers=admin_headers,
        json={"generate_invoice": True, "invoice_date": "2026-05-10"},
    )
    inv = [
        i for i in client.get("/invoices", headers=admin_headers).json()
        if i["order_id"] == order["id"]
    ][0]

    # Dispatch -> balance drops 50 -> 30
    disp_resp = client.post(f"/invoices/{inv['id']}/dispatch", headers=admin_headers, json={})
    assert disp_resp.status_code == 201
    db.expire_all()
    assert get_balance(db, murukku.id) == Decimal("30.000")

    # Cancel -> creates Credit Note and reverses 20 packets via CREDIT_NOTE ledger IN
    cn_resp = client.post(
        f"/invoices/{inv['id']}/cancel",
        headers=admin_headers,
        json={"reason": "Customer cancelled order before delivery", "credit_note_date": "2026-05-11"},
    )
    assert cn_resp.status_code == 200, cn_resp.text
    cn = cn_resp.json()
    assert cn["credit_note_number"] == "CN/2026-27/0001"

    db.expire_all()
    assert get_balance(db, murukku.id) == Decimal("50.000")

    cn_ledger = db.scalar(
        select(StockLedger).where(
            StockLedger.source_type == LedgerSourceType.CREDIT_NOTE,
            StockLedger.source_id == cn["id"],
        )
    )
    assert cn_ledger is not None
    assert Decimal(cn_ledger.qty_in) == Decimal("20.000")

    inv_after = client.get(f"/invoices/{inv['id']}", headers=admin_headers).json()
    assert inv_after["status"] == InvoiceStatus.CANCELLED.value
    order_after = client.get(f"/orders/{order['id']}", headers=admin_headers).json()
    assert order_after["status"] == OrderStatus.CANCELLED.value

    # Cannot cancel twice
    assert (
        client.post(
            f"/invoices/{inv['id']}/cancel",
            headers=admin_headers,
            json={"reason": "Duplicate cancel"},
        ).status_code
        == 409
    )
