from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.decimal_utils import quantize_money, to_decimal
from app.models.core import User
from app.models.enums import UserRole
from app.models.sales import Order
from app.models.transactions import ProductionConsumption, ProductionRun
from app.services.payments import get_outstanding_summary
from app.services.reports import report_product_margins
from app.services.stock import get_stock_summary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/owner")
def get_owner_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(UserRole.OWNER, UserRole.ADMIN, UserRole.ACCOUNTANT)
    ),
) -> dict[str, Any]:
    """Owner summary: today's orders, stock vs reorder, variance alerts, margins, outstanding."""
    today = date.today()
    todays_orders = list(
        db.scalars(
            select(Order)
            .where(Order.order_date == today)
            .order_by(Order.id.desc())
        )
    )
    today_total = quantize_money(
        sum((to_decimal(o.total_amount) for o in todays_orders), Decimal("0.00"))
    )

    stock_summary = get_stock_summary(db)
    stock_vs_reorder = [
        {
            "item_id": i.item_id,
            "sku": i.sku,
            "name": i.name,
            "item_type": i.item_type.value,
            "closing": str(i.closing),
            "below_reorder_level": i.below_reorder_level,
        }
        for i in stock_summary.items
    ]

    recent_runs = list(
        db.scalars(
            select(ProductionRun)
            .options(
                selectinload(ProductionRun.product),
                selectinload(ProductionRun.consumptions).selectinload(
                    ProductionConsumption.item
                ),
            )
            .order_by(ProductionRun.id.desc())
            .limit(20)
        )
    )
    variance_alerts = []
    for run in recent_runs:
        flagged_lines = [
            {
                "item_name": c.item.name,
                "planned_qty": str(c.planned_qty),
                "actual_qty": str(c.actual_qty),
                "variance_pct": str(c.variance_pct),
            }
            for c in run.consumptions
            if c.flagged
        ]
        if run.yield_flagged or flagged_lines:
            variance_alerts.append(
                {
                    "run_id": run.id,
                    "run_number": run.run_number,
                    "run_date": run.run_date.isoformat(),
                    "product_name": run.product.name,
                    "yield_variance_pct": str(run.yield_variance_pct),
                    "yield_flagged": run.yield_flagged,
                    "flagged_inputs": flagged_lines,
                }
            )

    margins = report_product_margins(db)["rows"]
    outstanding = get_outstanding_summary(db)

    return {
        "as_of_date": today.isoformat(),
        "today_orders": {
            "count": len(todays_orders),
            "total_amount": str(today_total),
            "orders": [
                {
                    "id": o.id,
                    "order_number": o.order_number,
                    "status": o.status.value,
                    "total_amount": str(o.total_amount),
                }
                for o in todays_orders
            ],
        },
        "stock_levels": stock_vs_reorder,
        "low_stock_alerts": [x for x in stock_vs_reorder if x["below_reorder_level"]],
        "variance_alerts": variance_alerts,
        "latest_product_margins": margins,
        "total_outstanding_dues": str(outstanding.total_outstanding),
    }
