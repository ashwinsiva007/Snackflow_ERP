from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.decimal_utils import (
    quantize_money,
    quantize_qty,
    quantize_rate,
    to_decimal,
)
from app.models.bom import Bom, BomLine
from app.models.core import AppSettings
from app.models.enums import (
    BomLineBasis,
    CostType,
    ItemType,
    LedgerSourceType,
    ProductionRunStatus,
)
from app.models.masters import Item, Unit
from app.models.transactions import CostEntry, ProductionConsumption, ProductionRun
from app.schemas.production import (
    CostBreakdownItem,
    CostEntryCreate,
    ProductionCostSummary,
    ProductionPreviewLine,
    ProductionPreviewResponse,
    ProductionRunCreate,
)
from app.services.audit import write_audit_log
from app.services.ledger import post_in, post_out
from app.services.units import convert_to_base_unit

VARIANCE_QUANT = Decimal("0.0001")
DEFAULT_TOLERANCE_PCT = Decimal("3.000")


def _compute_variance_pct(actual: Decimal, planned: Decimal) -> Decimal:
    """Return percentage variance ((actual - planned) / planned) * 100."""
    if planned == Decimal("0"):
        return Decimal("0.0000") if actual == Decimal("0") else Decimal("100.0000")
    pct = ((actual - planned) / planned) * Decimal("100")
    return pct.quantize(VARIANCE_QUANT, rounding=ROUND_HALF_UP)


def _is_flagged(variance_pct: Decimal, tolerance_percent: Decimal) -> bool:
    """
    Flag consumption or yield variance ONLY when abs(variance_pct) is STRICTLY
    greater than tolerance_percent (e.g. with 3% tolerance:
    -3% pouch variance -> abs(-3) > 3 is False (NOT flagged);
    -10% carton variance -> abs(-10) > 3 is True (flagged)).
    """
    return abs(variance_pct) > tolerance_percent


def _resolve_bom_for_product(db: Session, product: Item) -> Bom:
    """Look up active BOM by product_family first, falling back to direct product_id."""
    bom = None
    if product.product_family:
        bom = db.scalar(
            select(Bom)
            .options(selectinload(Bom.lines).selectinload(BomLine.item))
            .where(
                Bom.product_family == product.product_family,
                Bom.is_active.is_(True),
            )
        )
    if bom is None:
        bom = db.scalar(
            select(Bom)
            .options(selectinload(Bom.lines).selectinload(BomLine.item))
            .where(Bom.product_id == product.id, Bom.is_active.is_(True))
        )
    if bom is None:
        raise ValueError(f"No active BOM found for product '{product.name}'")
    return bom


def _is_pouch_item(item: Item) -> bool:
    return item.item_type == ItemType.PACKAGING and "pouch" in item.name.lower()


def _is_carton_item(item: Item) -> bool:
    return item.item_type == ItemType.PACKAGING and "carton" in item.name.lower()


def create_production_run(
    db: Session, payload: ProductionRunCreate, user_id: int
) -> ProductionRun:
    """
    Execute a production run in ONE atomic DB transaction:
    1. Resolve BOM via product_family + pack_size_factor.
    2. Compute planned consumption and yield variance.
    3. Post PRODUCTION_ISSUE, PRODUCTION_WASTE (damaged pouches), and PRODUCTION_OUTPUT
       rows to the append-only stock_ledger.
    4. Persist production_consumption with variance % and strict tolerance flagging.
    5. Write audit_log entry.
    """
    product = db.get(Item, payload.product_id)
    if product is None or product.item_type != ItemType.FINISHED:
        raise ValueError("product_id must reference an active FINISHED item")

    bom = _resolve_bom_for_product(db, product)
    batches = quantize_qty(to_decimal(payload.batches))
    actual_output = quantize_qty(to_decimal(payload.actual_output))
    damaged_pouches = quantize_qty(to_decimal(payload.damaged_pouches))

    pack_factor = to_decimal(product.pack_size_factor)
    if pack_factor <= Decimal("0"):
        raise ValueError("Product pack_size_factor must be > 0")

    expected_output = quantize_qty((batches * to_decimal(bom.batch_yield_packets)) / pack_factor)

    cfg = db.scalar(select(AppSettings).limit(1))
    tolerance_pct = (
        to_decimal(cfg.variance_tolerance_percent)
        if cfg is not None
        else DEFAULT_TOLERANCE_PCT
    )

    yield_variance_pct = _compute_variance_pct(actual_output, expected_output)
    yield_flagged = _is_flagged(yield_variance_pct, tolerance_pct)

    # Convert caller-supplied input quantities into each item's base unit
    input_qty_by_item: dict[int, Decimal] = {}
    for entry in payload.inputs:
        if entry.item_id in input_qty_by_item:
            raise ValueError(f"Duplicate input item_id {entry.item_id} in inputs")
        item = db.get(Item, entry.item_id)
        if item is None:
            raise ValueError(f"Input item {entry.item_id} not found")
        base_qty, _ = convert_to_base_unit(
            db, item, to_decimal(entry.qty), unit_ref=entry.unit
        )
        input_qty_by_item[entry.item_id] = base_qty

    bom_item_ids = {line.item_id for line in bom.lines}
    extra_items = set(input_qty_by_item.keys()) - bom_item_ids
    if extra_items:
        raise ValueError(f"Input item(s) not in BOM: {sorted(extra_items)}")

    # Map optional top-level cartons_used to the BOM carton item if provided
    if payload.cartons_used is not None:
        carton_lines = [line for line in bom.lines if _is_carton_item(line.item)]
        if len(carton_lines) != 1:
            raise ValueError(
                "Cannot map cartons_used unambiguously; pass carton in inputs list"
            )
        carton_item = carton_lines[0].item
        if carton_item.id in input_qty_by_item:
            raise ValueError(
                "Cartons specified in both inputs and cartons_used; specify only one"
            )
        carton_base_qty, _ = convert_to_base_unit(
            db,
            carton_item,
            to_decimal(payload.cartons_used),
            unit_ref=payload.cartons_unit,
        )
        input_qty_by_item[carton_item.id] = carton_base_qty

    run_date = payload.run_date or date.today()
    temp_number = payload.run_number or f"TMP-{uuid4().hex[:12]}"

    run = ProductionRun(
        run_number=temp_number,
        product_id=product.id,
        bom_id=bom.id,
        batches=batches,
        expected_output=expected_output,
        actual_output=actual_output,
        damaged_pouches=damaged_pouches,
        yield_variance_pct=yield_variance_pct,
        yield_flagged=yield_flagged,
        status=ProductionRunStatus.POSTED,
        tolerance_percent=tolerance_pct,
        run_date=run_date,
        notes=payload.notes,
        user_id=user_id,
    )
    db.add(run)
    db.flush()

    if not payload.run_number:
        run.run_number = f"PR-{run.id:05d}"

    tx_dt = datetime.combine(run_date, datetime.min.time(), tzinfo=timezone.utc)
    total_material_packaging_cost = Decimal("0")

    for line in bom.lines:
        bom_item = line.item
        line_base_qty, _ = convert_to_base_unit(
            db, bom_item, to_decimal(line.qty), unit_ref=line.unit_id
        )

        if line.basis == BomLineBasis.PER_BATCH:
            planned_qty = quantize_qty(batches * line_base_qty)
        else:
            qty_per_packet = line_base_qty / to_decimal(bom.batch_yield_packets)
            planned_qty = quantize_qty(expected_output * qty_per_packet)

        if _is_pouch_item(bom_item):
            # Good pouches default to actual_output unless explicitly provided in inputs.
            good_pouches = input_qty_by_item.get(bom_item.id, actual_output)
            waste_pouches = damaged_pouches
            total_actual_qty = quantize_qty(good_pouches + waste_pouches)

            unit_cost = Decimal("0.0000")
            if good_pouches > Decimal("0"):
                issue_row = post_out(
                    db,
                    item_id=bom_item.id,
                    qty=good_pouches,
                    source_type=LedgerSourceType.PRODUCTION_ISSUE,
                    source_id=run.id,
                    tx_date=tx_dt,
                    notes=f"Production {run.run_number} good pouches",
                )
                unit_cost = issue_row.rate
            if waste_pouches > Decimal("0"):
                waste_row = post_out(
                    db,
                    item_id=bom_item.id,
                    qty=waste_pouches,
                    source_type=LedgerSourceType.PRODUCTION_WASTE,
                    source_id=run.id,
                    tx_date=tx_dt,
                    notes=f"Production {run.run_number} damaged pouches",
                )
                unit_cost = waste_row.rate
        else:
            if bom_item.id not in input_qty_by_item:
                raise ValueError(
                    f"Missing actual issued quantity for BOM item '{bom_item.name}'"
                )
            total_actual_qty = quantize_qty(input_qty_by_item[bom_item.id])
            unit_cost = Decimal("0.0000")
            if total_actual_qty > Decimal("0"):
                issue_row = post_out(
                    db,
                    item_id=bom_item.id,
                    qty=total_actual_qty,
                    source_type=LedgerSourceType.PRODUCTION_ISSUE,
                    source_id=run.id,
                    tx_date=tx_dt,
                    notes=f"Production {run.run_number} issue",
                )
                unit_cost = issue_row.rate

        variance_pct = _compute_variance_pct(total_actual_qty, planned_qty)
        flagged = _is_flagged(variance_pct, tolerance_pct)

        db.add(
            ProductionConsumption(
                production_run_id=run.id,
                item_id=bom_item.id,
                planned_qty=planned_qty,
                actual_qty=total_actual_qty,
                variance_pct=variance_pct,
                flagged=flagged,
                unit_cost=quantize_rate(unit_cost),
            )
        )
        total_material_packaging_cost += total_actual_qty * unit_cost

    output_rate = quantize_rate(total_material_packaging_cost / actual_output)
    post_in(
        db,
        item_id=product.id,
        qty=actual_output,
        rate=output_rate,
        source_type=LedgerSourceType.PRODUCTION_OUTPUT,
        source_id=run.id,
        tx_date=tx_dt,
        notes=f"Production {run.run_number} output",
    )

    db.flush()

    write_audit_log(
        db,
        user_id=user_id,
        entity="production_run",
        entity_id=run.id,
        action="CREATE",
        before=None,
        after={
            "run_number": run.run_number,
            "product_id": run.product_id,
            "bom_id": run.bom_id,
            "batches": run.batches,
            "expected_output": run.expected_output,
            "actual_output": run.actual_output,
            "damaged_pouches": run.damaged_pouches,
            "yield_variance_pct": run.yield_variance_pct,
            "yield_flagged": run.yield_flagged,
            "tolerance_percent": run.tolerance_percent,
        },
    )

    db.commit()
    return get_production_run(db, run.id)  # type: ignore[return-value]


def get_production_run(db: Session, run_id: int) -> ProductionRun | None:
    return db.scalar(
        select(ProductionRun)
        .options(
            selectinload(ProductionRun.consumptions),
            selectinload(ProductionRun.cost_entries),
        )
        .where(ProductionRun.id == run_id)
    )


def add_cost_entry(
    db: Session, run_id: int, payload: CostEntryCreate, user_id: int
) -> CostEntry:
    run = db.scalar(
        select(ProductionRun)
        .options(selectinload(ProductionRun.cost_entries))
        .where(ProductionRun.id == run_id)
    )
    if run is None:
        raise ValueError(f"Production run {run_id} not found")

    before_total = quantize_money(
        sum((to_decimal(c.amount) for c in run.cost_entries), Decimal("0.00"))
    )
    amount = quantize_money(to_decimal(payload.amount))

    entry = CostEntry(
        production_run_id=run.id,
        cost_type=payload.cost_type,
        amount=amount,
        description=payload.description,
        user_id=user_id,
    )
    db.add(entry)
    db.flush()

    after_total = quantize_money(before_total + amount)
    write_audit_log(
        db,
        user_id=user_id,
        entity="production_run",
        entity_id=run.id,
        action="ADD_COST",
        before={"overhead_total": before_total},
        after={
            "overhead_total": after_total,
            "added_cost_type": payload.cost_type.value,
            "added_amount": amount,
        },
    )

    db.commit()
    db.refresh(entry)
    return entry


def get_cost_summary(db: Session, run_id: int) -> ProductionCostSummary:
    run = db.scalar(
        select(ProductionRun)
        .options(
            selectinload(ProductionRun.consumptions).selectinload(
                ProductionConsumption.item
            ),
            selectinload(ProductionRun.cost_entries),
        )
        .where(ProductionRun.id == run_id)
    )
    if run is None:
        raise ValueError(f"Production run {run_id} not found")

    raw_cost = Decimal("0.00")
    pkg_cost = Decimal("0.00")
    breakdown_items: list[CostBreakdownItem] = []

    for c in run.consumptions:
        line_cost = quantize_money(to_decimal(c.actual_qty) * to_decimal(c.unit_cost))
        if c.item.item_type == ItemType.RAW:
            raw_cost = quantize_money(raw_cost + line_cost)
        elif c.item.item_type == ItemType.PACKAGING:
            pkg_cost = quantize_money(pkg_cost + line_cost)
        breakdown_items.append(
            CostBreakdownItem(
                item_id=c.item_id,
                item_name=c.item.name,
                item_type=c.item.item_type,
                actual_qty=quantize_qty(to_decimal(c.actual_qty)),
                unit_cost=quantize_rate(to_decimal(c.unit_cost)),
                line_cost=line_cost,
            )
        )

    labour_cost = Decimal("0.00")
    gas_power_cost = Decimal("0.00")
    other_cost = Decimal("0.00")

    for ce in run.cost_entries:
        amt = quantize_money(to_decimal(ce.amount))
        if ce.cost_type == CostType.LABOUR:
            labour_cost = quantize_money(labour_cost + amt)
        elif ce.cost_type == CostType.GAS_POWER:
            gas_power_cost = quantize_money(gas_power_cost + amt)
        else:
            other_cost = quantize_money(other_cost + amt)

    overhead_cost = quantize_money(labour_cost + gas_power_cost + other_cost)
    total_cost = quantize_money(raw_cost + pkg_cost + overhead_cost)
    good_output = quantize_qty(to_decimal(run.actual_output))
    cost_per_good_packet = quantize_money(total_cost / good_output)

    return ProductionCostSummary(
        production_run_id=run.id,
        run_number=run.run_number,
        product_id=run.product_id,
        good_output=good_output,
        raw_material_cost=raw_cost,
        packaging_cost=pkg_cost,
        overhead_cost=overhead_cost,
        labour_cost=labour_cost,
        gas_power_cost=gas_power_cost,
        other_overhead_cost=other_cost,
        total_cost=total_cost,
        cost_per_good_packet=cost_per_good_packet,
        items=breakdown_items,
    )


def preview_production_run(
    db: Session, payload: ProductionRunCreate
) -> ProductionPreviewResponse:
    """Dry-run calculation of planned consumption, variances, and flags without DB writes."""
    product = db.get(Item, payload.product_id)
    if product is None or product.item_type != ItemType.FINISHED:
        raise ValueError("product_id must reference an active FINISHED item")

    bom = _resolve_bom_for_product(db, product)
    batches = quantize_qty(to_decimal(payload.batches))
    actual_output = quantize_qty(to_decimal(payload.actual_output))
    damaged_pouches = quantize_qty(to_decimal(payload.damaged_pouches))
    pack_factor = to_decimal(product.pack_size_factor)
    expected_output = quantize_qty((batches * to_decimal(bom.batch_yield_packets)) / pack_factor)

    cfg = db.scalar(select(AppSettings).limit(1))
    tolerance_pct = (
        to_decimal(cfg.variance_tolerance_percent)
        if cfg is not None
        else DEFAULT_TOLERANCE_PCT
    )
    yield_variance_pct = _compute_variance_pct(actual_output, expected_output)
    yield_flagged = _is_flagged(yield_variance_pct, tolerance_pct)

    input_qty_by_item: dict[int, Decimal] = {}
    for entry in payload.inputs:
        item = db.get(Item, entry.item_id)
        if item is None:
            raise ValueError(f"Input item {entry.item_id} not found")
        base_qty, _ = convert_to_base_unit(
            db, item, to_decimal(entry.qty), unit_ref=entry.unit
        )
        input_qty_by_item[entry.item_id] = base_qty

    if payload.cartons_used is not None:
        carton_lines = [line for line in bom.lines if _is_carton_item(line.item)]
        if len(carton_lines) == 1 and carton_lines[0].item.id not in input_qty_by_item:
            carton_base_qty, _ = convert_to_base_unit(
                db,
                carton_lines[0].item,
                to_decimal(payload.cartons_used),
                unit_ref=payload.cartons_unit,
            )
            input_qty_by_item[carton_lines[0].item.id] = carton_base_qty

    preview_lines: list[ProductionPreviewLine] = []
    for line in bom.lines:
        bom_item = line.item
        line_base_qty, _ = convert_to_base_unit(
            db, bom_item, to_decimal(line.qty), unit_ref=line.unit_id
        )
        if line.basis == BomLineBasis.PER_BATCH:
            planned_qty = quantize_qty(batches * line_base_qty)
        else:
            qty_per_packet = line_base_qty / to_decimal(bom.batch_yield_packets)
            planned_qty = quantize_qty(expected_output * qty_per_packet)

        if _is_pouch_item(bom_item):
            good_pouches = input_qty_by_item.get(bom_item.id, actual_output)
            total_actual = quantize_qty(good_pouches + damaged_pouches)
        else:
            total_actual = quantize_qty(input_qty_by_item.get(bom_item.id, planned_qty))

        variance_pct = _compute_variance_pct(total_actual, planned_qty)
        flagged = _is_flagged(variance_pct, tolerance_pct)
        base_u = db.get(Unit, bom_item.base_unit_id)
        preview_lines.append(
            ProductionPreviewLine(
                item_id=bom_item.id,
                item_name=bom_item.name,
                item_type=bom_item.item_type,
                unit_code=base_u.code if base_u else "",
                planned_qty=planned_qty,
                actual_qty=total_actual,
                variance_pct=variance_pct,
                flagged=flagged,
            )
        )

    return ProductionPreviewResponse(
        product_id=product.id,
        product_name=product.name,
        bom_id=bom.id,
        batches=batches,
        tolerance_percent=tolerance_pct,
        expected_output=expected_output,
        actual_output=actual_output,
        damaged_pouches=damaged_pouches,
        yield_variance_pct=yield_variance_pct,
        yield_flagged=yield_flagged,
        lines=preview_lines,
    )
