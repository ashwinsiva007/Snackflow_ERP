from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import BomLineBasis
from app.models.masters import Item, Unit


class Bom(Base):
    __tablename__ = "boms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    product_family: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    product_id: Mapped[Optional[int]] = mapped_column(ForeignKey("items.id"), nullable=True)
    batch_yield_packets: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    product: Mapped[Optional["Item"]] = relationship(foreign_keys=[product_id])
    lines: Mapped[list["BomLine"]] = relationship(
        back_populates="bom", cascade="all, delete-orphan", order_by="BomLine.id"
    )


class BomLine(Base):
    __tablename__ = "bom_lines"
    __table_args__ = (UniqueConstraint("bom_id", "item_id", name="uq_bom_line_item"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bom_id: Mapped[int] = mapped_column(ForeignKey("boms.id"), nullable=False, index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id"), nullable=False)
    basis: Mapped[BomLineBasis] = mapped_column(
        SAEnum(BomLineBasis, native_enum=False, length=24),
        nullable=False,
        default=BomLineBasis.PER_BATCH,
        server_default=BomLineBasis.PER_BATCH.value,
    )

    bom: Mapped["Bom"] = relationship(back_populates="lines")
    item: Mapped["Item"] = relationship()
    unit: Mapped["Unit"] = relationship()
