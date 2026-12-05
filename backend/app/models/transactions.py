from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.bom import Bom
from app.models.enums import CostType, LedgerSourceType, ProductionRunStatus
from app.models.masters import Item, Supplier, Unit


class Purchase(Base):
    __tablename__ = "purchases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    invoice_ref: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    supplier: Mapped["Supplier"] = relationship()
    lines: Mapped[list["PurchaseLine"]] = relationship(
        back_populates="purchase", cascade="all, delete-orphan", order_by="PurchaseLine.id"
    )


class PurchaseLine(Base):
    __tablename__ = "purchase_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"), nullable=False, index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), nullable=False)
    input_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    input_unit_id: Mapped[int] = mapped_column(ForeignKey("units.id"), nullable=False)
    base_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    purchase: Mapped["Purchase"] = relationship(back_populates="lines")
    item: Mapped["Item"] = relationship()
    input_unit: Mapped["Unit"] = relationship()


class ProductionRun(Base):
    __tablename__ = "production_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("items.id"), nullable=False)
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"), nullable=False)
    batches: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    expected_output: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    actual_output: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    damaged_pouches: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000"), server_default="0.000"
    )
    yield_variance_pct: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    yield_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[ProductionRunStatus] = mapped_column(
        SAEnum(ProductionRunStatus, native_enum=False, length=24),
        nullable=False,
        default=ProductionRunStatus.POSTED,
    )
    tolerance_percent: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False)
    run_date: Mapped[date] = mapped_column(Date, nullable=False, server_default=func.current_date())
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    product: Mapped["Item"] = relationship()
    bom: Mapped["Bom"] = relationship()
    consumptions: Mapped[list["ProductionConsumption"]] = relationship(
        back_populates="production_run", cascade="all, delete-orphan", order_by="ProductionConsumption.id"
    )
    cost_entries: Mapped[list["CostEntry"]] = relationship(
        back_populates="production_run", cascade="all, delete-orphan", order_by="CostEntry.id"
    )


class ProductionConsumption(Base):
    __tablename__ = "production_consumption"
    __table_args__ = (
        UniqueConstraint("production_run_id", "item_id", name="uq_prod_consumption_run_item"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    production_run_id: Mapped[int] = mapped_column(
        ForeignKey("production_runs.id"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), nullable=False)
    planned_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    actual_qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    variance_pct: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)

    production_run: Mapped["ProductionRun"] = relationship(back_populates="consumptions")
    item: Mapped["Item"] = relationship()


class CostEntry(Base):
    __tablename__ = "cost_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    production_run_id: Mapped[int] = mapped_column(
        ForeignKey("production_runs.id"), nullable=False, index=True
    )
    cost_type: Mapped[CostType] = mapped_column(
        SAEnum(CostType, native_enum=False, length=24), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    production_run: Mapped["ProductionRun"] = relationship(back_populates="cost_entries")


class StockAdjustment(Base):
    __tablename__ = "stock_adjustments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    adjustment_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), nullable=False)
    qty_delta: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    item: Mapped["Item"] = relationship()


class StockLedger(Base):
    """Append-only stock ledger; stock balances are derived, never stored."""

    __tablename__ = "stock_ledger"
    __table_args__ = (
        CheckConstraint("qty_in >= 0", name="ck_stock_ledger_qty_in_nonneg"),
        CheckConstraint("qty_out >= 0", name="ck_stock_ledger_qty_out_nonneg"),
        CheckConstraint(
            "(qty_in > 0 AND qty_out = 0) OR (qty_out > 0 AND qty_in = 0)",
            name="ck_stock_ledger_single_direction",
        ),
        Index("ix_stock_ledger_item_date", "item_id", "tx_date", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), nullable=False)
    tx_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    source_type: Mapped[LedgerSourceType] = mapped_column(
        SAEnum(LedgerSourceType, native_enum=False, length=32), nullable=False, index=True
    )
    source_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    qty_in: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000"), server_default="0.000"
    )
    qty_out: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False, default=Decimal("0.000"), server_default="0.000"
    )
    rate: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    avg_rate_after: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0.0000"), server_default="0.0000"
    )
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    item: Mapped["Item"] = relationship()
