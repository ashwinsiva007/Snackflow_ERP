"""Idempotent seed script: `python -m app.seed`."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.bom import Bom, BomLine
from app.models.core import AppSettings, User
from app.models.enums import (
    BomLineBasis,
    CustomerType,
    ItemType,
    LedgerSourceType,
    UserRole,
)
from app.models.masters import Customer, Item, PriceList, Supplier, Unit, UnitConversion
from app.services.ledger import post_in

SEED_USERS = [
    ("admin", "admin@snackflow.local", "System Admin", "admin123", UserRole.ADMIN),
    (
        "production",
        "production@snackflow.local",
        "Production Manager",
        "prod123",
        UserRole.PRODUCTION,
    ),
    (
        "accountant",
        "accountant@snackflow.local",
        "Accounts Officer",
        "acct123",
        UserRole.ACCOUNTANT,
    ),
    ("owner", "owner@snackflow.local", "Factory Owner", "owner123", UserRole.OWNER),
    (
        "salesman_a",
        "salesman_a@snackflow.local",
        "Salesman A",
        "sales123",
        UserRole.SALESMAN,
    ),
    (
        "salesman_b",
        "salesman_b@snackflow.local",
        "Salesman B",
        "sales123",
        UserRole.SALESMAN,
    ),
]


def seed_database(db: Session) -> bool:
    """
    Populate initial master data, BOM, customers, supplier, and OPENING stock ledger rows.
    Returns True if seed ran, False if already seeded.
    """
    if db.scalar(select(AppSettings).limit(1)) is not None:
        return False

    # 1. Company settings (Tamil Nadu, 3% variance tolerance)
    db.add(
        AppSettings(
            company_name="SnackFlow Foods Pvt Ltd",
            company_state="Tamil Nadu",
            company_state_code="33",
            company_gstin="33AABCS1429B1Z5",
            variance_tolerance_percent=Decimal("3.000"),
        )
    )

    # 2. Users (one per role + Salesman A & Salesman B)
    users_by_name: dict[str, User] = {}
    for username, email, full_name, pwd, role in SEED_USERS:
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            password_hash=hash_password(pwd),
            role=role,
        )
        db.add(user)
        users_by_name[username] = user
    db.flush()

    # 3. Units & conversions
    unit_defs = [
        ("kg", "Kilogram"),
        ("g", "Gram"),
        ("L", "Litre"),
        ("ml", "Millilitre"),
        ("piece", "Piece"),
        ("packet", "Packet"),
        ("carton", "Carton"),
    ]
    units: dict[str, Unit] = {}
    for code, name in unit_defs:
        u = Unit(code=code, name=name)
        db.add(u)
        units[code] = u
    db.flush()

    conversions = [
        ("kg", "g", Decimal("1000.000000")),
        ("g", "kg", Decimal("0.001000")),
        ("L", "ml", Decimal("1000.000000")),
        ("ml", "L", Decimal("0.001000")),
        ("carton", "packet", Decimal("20.000000")),
        ("packet", "carton", Decimal("0.050000")),
    ]
    for f_code, t_code, factor in conversions:
        db.add(
            UnitConversion(
                from_unit_id=units[f_code].id,
                to_unit_id=units[t_code].id,
                factor=factor,
                item_id=None,
            )
        )
    db.flush()

    # 4. Items (RAW, PACKAGING, FINISHED)
    # HSN 19059090 is used for traditional savoury snacks (namkeen/murukku) under Chapter 1905.
    item_specs = [
        {
            "sku": "RAW-FLOUR",
            "name": "Flour",
            "item_type": ItemType.RAW,
            "unit": "kg",
            "hsn_code": "1102",
            "gst_percent": Decimal("0.00"),
            "reorder_level": Decimal("25.000"),
            "selling_price": None,
            "product_family": None,
            "pack_size_factor": Decimal("1.000000"),
            "opening_qty": Decimal("100.000"),
            "opening_rate": Decimal("42.0000"),
        },
        {
            "sku": "RAW-OIL",
            "name": "Cooking oil",
            "item_type": ItemType.RAW,
            "unit": "L",
            "hsn_code": "1512",
            "gst_percent": Decimal("5.00"),
            "reorder_level": Decimal("15.000"),
            "selling_price": None,
            "product_family": None,
            "pack_size_factor": Decimal("1.000000"),
            "opening_qty": Decimal("30.000"),
            "opening_rate": Decimal("140.0000"),
        },
        {
            "sku": "RAW-SPICE",
            "name": "Salt and spice mix",
            "item_type": ItemType.RAW,
            "unit": "kg",
            "hsn_code": "0910",
            "gst_percent": Decimal("5.00"),
            "reorder_level": Decimal("2.000"),
            "selling_price": None,
            "product_family": None,
            "pack_size_factor": Decimal("1.000000"),
            "opening_qty": Decimal("5.000"),
            "opening_rate": Decimal("200.0000"),
        },
        {
            "sku": "PKG-POUCH-200G",
            "name": "200 g pouch",
            "item_type": ItemType.PACKAGING,
            "unit": "piece",
            "hsn_code": "3923",
            "gst_percent": Decimal("18.00"),
            "reorder_level": Decimal("100.000"),
            "selling_price": None,
            "product_family": None,
            "pack_size_factor": Decimal("1.000000"),
            "opening_qty": Decimal("500.000"),
            "opening_rate": Decimal("2.5000"),
        },
        {
            "sku": "PKG-CARTON",
            "name": "Carton",
            "item_type": ItemType.PACKAGING,
            "unit": "piece",
            "hsn_code": "4819",
            "gst_percent": Decimal("18.00"),
            "reorder_level": Decimal("10.000"),
            "selling_price": None,
            "product_family": None,
            "pack_size_factor": Decimal("1.000000"),
            "opening_qty": Decimal("30.000"),
            "opening_rate": Decimal("15.0000"),
        },
        {
            "sku": "FIN-MURUKKU-200G",
            "name": "Murukku 200 g",
            "item_type": ItemType.FINISHED,
            "unit": "packet",
            "hsn_code": "19059090",
            "gst_percent": Decimal("5.00"),
            "reorder_level": Decimal("20.000"),
            "selling_price": Decimal("50.00"),
            "product_family": "MURUKKU",
            "pack_size_factor": Decimal("1.000000"),
            "opening_qty": Decimal("50.000"),
            "opening_rate": Decimal("0.0000"),
        },
    ]

    items_by_sku: dict[str, Item] = {}
    opening_tx_dt = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    for spec in item_specs:
        item = Item(
            sku=spec["sku"],
            name=spec["name"],
            item_type=spec["item_type"],
            base_unit_id=units[spec["unit"]].id,
            hsn_code=spec["hsn_code"],
            gst_percent=spec["gst_percent"],
            reorder_level=spec["reorder_level"],
            selling_price=spec["selling_price"],
            product_family=spec["product_family"],
            pack_size_factor=spec["pack_size_factor"],
        )
        db.add(item)
        db.flush()
        items_by_sku[spec["sku"]] = item

        post_in(
            db,
            item_id=item.id,
            qty=spec["opening_qty"],
            rate=spec["opening_rate"],
            source_type=LedgerSourceType.OPENING,
            source_id=item.id,
            tx_date=opening_tx_dt,
            notes=f"Opening balance for {item.name}",
        )

    # Default price list entry for Murukku 200 g
    db.add(
        PriceList(
            item_id=items_by_sku["FIN-MURUKKU-200G"].id,
            customer_id=None,
            price=Decimal("50.00"),
            effective_from=date(2026, 1, 1),
        )
    )

    # 5. BOM: Murukku 200 g (1 batch = 200 packets)
    bom = Bom(
        name="Murukku Family BOM",
        product_family="MURUKKU",
        product_id=items_by_sku["FIN-MURUKKU-200G"].id,
        batch_yield_packets=Decimal("200.000"),
    )
    bom.lines = [
        BomLine(
            item_id=items_by_sku["RAW-FLOUR"].id,
            qty=Decimal("40.000"),
            unit_id=units["kg"].id,
            basis=BomLineBasis.PER_BATCH,
        ),
        BomLine(
            item_id=items_by_sku["RAW-OIL"].id,
            qty=Decimal("10.000"),
            unit_id=units["L"].id,
            basis=BomLineBasis.PER_BATCH,
        ),
        BomLine(
            item_id=items_by_sku["RAW-SPICE"].id,
            qty=Decimal("1.200"),
            unit_id=units["kg"].id,
            basis=BomLineBasis.PER_BATCH,
        ),
        BomLine(
            item_id=items_by_sku["PKG-POUCH-200G"].id,
            qty=Decimal("200.000"),
            unit_id=units["piece"].id,
            basis=BomLineBasis.PER_PACKET,
        ),
        BomLine(
            item_id=items_by_sku["PKG-CARTON"].id,
            qty=Decimal("10.000"),
            unit_id=units["piece"].id,
            basis=BomLineBasis.PER_PACKET,
        ),
    ]
    db.add(bom)

    # 6. Customers & Supplier
    db.add_all(
        [
            Customer(
                name="Retailer A",
                gstin="33AABCR1234A1Z5",
                state="Tamil Nadu",
                state_code="33",
                customer_type=CustomerType.RETAILER,
                salesman_id=users_by_name["salesman_a"].id,
            ),
            Customer(
                name="Distributor B",
                gstin="29AABCD5678B1Z2",
                state="Karnataka",
                state_code="29",
                customer_type=CustomerType.DISTRIBUTOR,
                salesman_id=users_by_name["salesman_b"].id,
            ),
            Supplier(
                name="Kaveri Agro Flour Mills",
                gstin="33AABCF9999C1Z1",
                state="Tamil Nadu",
                state_code="33",
            ),
        ]
    )

    db.commit()
    return True


def main() -> None:
    db = SessionLocal()
    try:
        seeded = seed_database(db)
        if seeded:
            print("Seed data loaded successfully.")
        else:
            print("Database already seeded; skipping.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
