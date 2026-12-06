from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.decimal_utils import quantize_money, quantize_qty, to_decimal
from app.models.core import User
from app.models.enums import ItemType, OrderStatus, UserRole
from app.models.masters import Customer, Item, PriceList
from app.models.sales import Order, OrderLine
from app.schemas.orders import (
    OrderCreate,
    OrderStockCheckLine,
    OrderStockCheckResponse,
    OrderUpdate,
    SalesmanCustomerSummary,
)
from app.services.audit import write_audit_log
from app.services.ledger import get_balance
from app.services.units import convert_to_base_unit


def _resolve_unit_price(db: Session, item: Item, customer_id: int) -> Decimal:
    """Resolve selling price: customer override > default price_list > item.selling_price."""
    override = db.scalar(
        select(PriceList.price).where(
            PriceList.item_id == item.id,
            PriceList.customer_id == customer_id,
            PriceList.is_active.is_(True),
        )
    )
    if override is not None:
        return quantize_money(to_decimal(override))

    default_price = db.scalar(
        select(PriceList.price).where(
            PriceList.item_id == item.id,
            PriceList.customer_id.is_(None),
            PriceList.is_active.is_(True),
        )
    )
    if default_price is not None:
        return quantize_money(to_decimal(default_price))

    if item.selling_price is not None:
        return quantize_money(to_decimal(item.selling_price))

    raise ValueError(f"No price configured for item '{item.name}'")


def _order_snapshot(order: Order) -> dict:
    return {
        "order_number": order.order_number,
        "status": order.status.value,
        "customer_id": order.customer_id,
        "salesman_id": order.salesman_id,
        "total_amount": order.total_amount,
        "notes": order.notes,
        "lines": [
            {
                "item_id": ln.item_id,
                "input_qty": ln.input_qty,
                "qty_packets": ln.qty_packets,
                "unit_price": ln.unit_price,
                "line_total": ln.line_total,
            }
            for ln in order.lines
        ],
    }


def _format_shortage_qty(qty: Decimal) -> str:
    if qty == qty.to_integral_value():
        return str(int(qty))
    return str(qty.normalize())


def create_order(db: Session, payload: OrderCreate, current_user: User) -> Order:
    """Create a salesman order idempotently using client_uuid, auto-filling prices."""
    client_uuid = payload.client_uuid or str(uuid4())
    existing = db.scalar(
        select(Order)
        .options(selectinload(Order.lines))
        .where(Order.client_uuid == client_uuid)
    )
    if existing is not None:
        if (
            current_user.role == UserRole.SALESMAN
            and existing.salesman_id != current_user.id
        ):
            raise PermissionError("Order belongs to another salesman")
        return existing

    customer = db.get(Customer, payload.customer_id)
    if customer is None or not customer.is_active:
        raise ValueError(f"Customer {payload.customer_id} not found")

    if (
        current_user.role == UserRole.SALESMAN
        and customer.salesman_id is not None
        and customer.salesman_id != current_user.id
    ):
        raise PermissionError("Salesman cannot create orders for another salesman's customer")

    order = Order(
        order_number=f"TMP-{uuid4().hex[:12]}",
        client_uuid=client_uuid,
        salesman_id=current_user.id,
        customer_id=customer.id,
        order_date=payload.order_date or date.today(),
        status=OrderStatus.SUBMITTED,
        notes=payload.notes,
        total_amount=Decimal("0.00"),
    )
    db.add(order)
    db.flush()
    order.order_number = f"ORD-{order.id:05d}"

    total_amount = Decimal("0.00")
    for line_in in payload.lines:
        item = db.get(Item, line_in.item_id)
        if item is None or not item.is_active:
            raise ValueError(f"Item {line_in.item_id} not found")
        if item.item_type != ItemType.FINISHED:
            raise ValueError(f"Item '{item.name}' is not a FINISHED product")

        input_qty = quantize_qty(to_decimal(line_in.qty))
        qty_packets, input_unit = convert_to_base_unit(
            db, item, input_qty, unit_ref=line_in.unit
        )
        unit_price = _resolve_unit_price(db, item, customer.id)
        line_total = quantize_money(qty_packets * unit_price)

        order.lines.append(
            OrderLine(
                item_id=item.id,
                input_qty=input_qty,
                input_unit_id=input_unit.id,
                qty_packets=qty_packets,
                unit_price=unit_price,
                line_total=line_total,
            )
        )
        total_amount = quantize_money(total_amount + line_total)

    order.total_amount = total_amount
    db.flush()

    write_audit_log(
        db,
        user_id=current_user.id,
        entity="order",
        entity_id=order.id,
        action="CREATE",
        before=None,
        after=_order_snapshot(order),
    )

    db.commit()
    return get_order(db, order.id)  # type: ignore[return-value]


def get_order(db: Session, order_id: int) -> Order | None:
    return db.scalar(
        select(Order).options(selectinload(Order.lines)).where(Order.id == order_id)
    )


def list_orders(db: Session, current_user: User) -> list[Order]:
    stmt = select(Order).options(selectinload(Order.lines)).order_by(Order.id.desc())
    if current_user.role == UserRole.SALESMAN:
        stmt = stmt.where(Order.salesman_id == current_user.id)
    return list(db.scalars(stmt))


def get_sales_summary_by_customer(
    db: Session, current_user: User
) -> list[SalesmanCustomerSummary]:
    stmt = (
        select(
            Customer.id.label("customer_id"),
            Customer.name.label("customer_name"),
            func.count(func.distinct(Order.id)).label("order_count"),
            func.coalesce(func.sum(OrderLine.qty_packets), 0).label("total_qty_packets"),
            func.coalesce(func.sum(OrderLine.line_total), 0).label("total_amount"),
        )
        .join(Order, Order.customer_id == Customer.id)
        .join(OrderLine, OrderLine.order_id == Order.id)
        .where(Order.status.notin_([OrderStatus.REJECTED, OrderStatus.CANCELLED]))
    )
    if current_user.role == UserRole.SALESMAN:
        stmt = stmt.where(Order.salesman_id == current_user.id)
    stmt = stmt.group_by(Customer.id, Customer.name).order_by(Customer.id)

    rows = db.execute(stmt).mappings().all()
    return [
        SalesmanCustomerSummary(
            customer_id=int(r["customer_id"]),
            customer_name=str(r["customer_name"]),
            order_count=int(r["order_count"]),
            total_qty_packets=quantize_qty(to_decimal(r["total_qty_packets"])),
            total_amount=quantize_money(to_decimal(r["total_amount"])),
        )
        for r in rows
    ]


def check_order_stock(db: Session, order: Order) -> OrderStockCheckResponse:
    """Compare each order line's required packets against derived stock_ledger balance."""
    lines_out: list[OrderStockCheckLine] = []
    all_ok = True

    for ln in order.lines:
        item = db.get(Item, ln.item_id)
        item_name = item.name if item else str(ln.item_id)
        required = quantize_qty(to_decimal(ln.qty_packets))
        available = get_balance(db, ln.item_id)
        shortage = quantize_qty(max(Decimal("0.000"), required - available))
        sufficient = shortage == Decimal("0.000")
        if not sufficient:
            all_ok = False
            msg = f"Shortage of {_format_shortage_qty(shortage)} packets"
        else:
            msg = "Sufficient stock"
        lines_out.append(
            OrderStockCheckLine(
                item_id=ln.item_id,
                item_name=item_name,
                required_qty=required,
                available_qty=available,
                shortage_qty=shortage,
                sufficient=sufficient,
                message=msg,
            )
        )

    return OrderStockCheckResponse(
        order_id=order.id,
        order_number=order.order_number,
        status=order.status.value,
        all_sufficient=all_ok,
        lines=lines_out,
    )


def update_order(
    db: Session, order: Order, payload: OrderUpdate, admin_user: User
) -> Order:
    """Allow admin to edit quantities and prices before approval/invoicing (audit logged)."""
    if order.status not in (OrderStatus.SUBMITTED, OrderStatus.PENDING_PRODUCTION):
        raise ValueError(
            f"Cannot edit order in status '{order.status.value}'; only SUBMITTED or PENDING_PRODUCTION orders can be edited"
        )

    before = _order_snapshot(order)

    if payload.notes is not None:
        order.notes = payload.notes

    if payload.lines is not None:
        order.lines.clear()
        db.flush()
        total_amount = Decimal("0.00")
        for line_in in payload.lines:
            item = db.get(Item, line_in.item_id)
            if item is None or item.item_type != ItemType.FINISHED:
                raise ValueError(f"Invalid FINISHED item {line_in.item_id}")

            input_qty = quantize_qty(to_decimal(line_in.qty))
            qty_packets, input_unit = convert_to_base_unit(
                db, item, input_qty, unit_ref=line_in.unit
            )
            unit_price = (
                quantize_money(to_decimal(line_in.unit_price))
                if line_in.unit_price is not None
                else _resolve_unit_price(db, item, order.customer_id)
            )
            line_total = quantize_money(qty_packets * unit_price)

            order.lines.append(
                OrderLine(
                    item_id=item.id,
                    input_qty=input_qty,
                    input_unit_id=input_unit.id,
                    qty_packets=qty_packets,
                    unit_price=unit_price,
                    line_total=line_total,
                )
            )
            total_amount = quantize_money(total_amount + line_total)
        order.total_amount = total_amount

    db.flush()
    after = _order_snapshot(order)
    write_audit_log(
        db,
        user_id=admin_user.id,
        entity="order",
        entity_id=order.id,
        action="UPDATE",
        before=before,
        after=after,
    )
    db.commit()
    return get_order(db, order.id)  # type: ignore[return-value]


def reject_order(
    db: Session, order: Order, reason: Optional[str], admin_user: User
) -> Order:
    if order.status not in (
        OrderStatus.SUBMITTED,
        OrderStatus.PENDING_PRODUCTION,
        OrderStatus.APPROVED,
    ):
        raise ValueError(f"Cannot reject order in status '{order.status.value}'")

    before = _order_snapshot(order)
    order.status = OrderStatus.REJECTED
    order.rejection_reason = reason
    db.flush()

    write_audit_log(
        db,
        user_id=admin_user.id,
        entity="order",
        entity_id=order.id,
        action="REJECT",
        before=before,
        after=_order_snapshot(order),
    )
    db.commit()
    return get_order(db, order.id)  # type: ignore[return-value]


def hold_order_pending_production(
    db: Session, order: Order, reason: Optional[str], admin_user: User
) -> Order:
    if order.status not in (OrderStatus.SUBMITTED, OrderStatus.APPROVED):
        raise ValueError(f"Cannot hold order in status '{order.status.value}'")

    before = _order_snapshot(order)
    order.status = OrderStatus.PENDING_PRODUCTION
    if reason:
        order.notes = f"{order.notes + ' | ' if order.notes else ''}Pending production: {reason}"
    db.flush()

    write_audit_log(
        db,
        user_id=admin_user.id,
        entity="order",
        entity_id=order.id,
        action="HOLD_PENDING_PRODUCTION",
        before=before,
        after=_order_snapshot(order),
    )
    db.commit()
    return get_order(db, order.id)  # type: ignore[return-value]


def approve_order(db: Session, order: Order, admin_user: User) -> Order:
    if order.status not in (OrderStatus.SUBMITTED, OrderStatus.PENDING_PRODUCTION):
        raise ValueError(f"Cannot approve order in status '{order.status.value}'")

    before = _order_snapshot(order)
    order.status = OrderStatus.APPROVED
    order.approved_by = admin_user.id
    order.approved_at = datetime.now(timezone.utc)
    db.flush()

    write_audit_log(
        db,
        user_id=admin_user.id,
        entity="order",
        entity_id=order.id,
        action="APPROVE",
        before=before,
        after=_order_snapshot(order),
    )
    db.commit()
    return get_order(db, order.id)  # type: ignore[return-value]
