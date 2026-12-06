from io import BytesIO
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import AppSettings, User
from app.models.enums import UserRole
from app.models.sales import CreditNote, Dispatch, Invoice, Order
from app.schemas.invoices import (
    CancelInvoiceRequest,
    CreditNoteRead,
    DispatchRead,
    DispatchRequest,
    InvoiceCreateFromOrder,
    InvoiceRead,
    InvoiceShareLinks,
)
from app.services.invoices import (
    cancel_invoice,
    create_invoice_from_order,
    dispatch_invoice,
    get_invoice,
)
from app.services.ledger import InsufficientStockError
from app.services.orders import get_order
from app.services.pdf import generate_invoice_pdf

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get("", response_model=list[InvoiceRead])
def list_invoices(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ADMIN,
            UserRole.ACCOUNTANT,
            UserRole.OWNER,
            UserRole.PRODUCTION,
            UserRole.SALESMAN,
        )
    ),
) -> list[Invoice]:
    stmt = (
        select(Invoice)
        .options(
            selectinload(Invoice.lines),
            selectinload(Invoice.credit_note),
        )
        .order_by(Invoice.id.desc())
    )
    if current_user.role == UserRole.SALESMAN:
        stmt = stmt.join(Order, Order.id == Invoice.order_id).where(
            Order.salesman_id == current_user.id
        )
    return list(db.scalars(stmt))


@router.get("/{invoice_id}", response_model=InvoiceRead)
def read_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ADMIN,
            UserRole.ACCOUNTANT,
            UserRole.OWNER,
            UserRole.PRODUCTION,
            UserRole.SALESMAN,
        )
    ),
) -> Invoice:
    inv = get_invoice(db, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if current_user.role == UserRole.SALESMAN:
        if inv.order is None or inv.order.salesman_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized for this invoice")
    return inv


@router.post("", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED)
def post_invoice_from_order(
    payload: InvoiceCreateFromOrder,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> Invoice:
    order = get_order(db, payload.order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    try:
        return create_invoice_from_order(
            db, order, admin_user, invoice_date=payload.invoice_date
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/{invoice_id}/dispatch",
    response_model=DispatchRead,
    status_code=status.HTTP_201_CREATED,
)
def post_dispatch_invoice(
    invoice_id: int,
    payload: DispatchRequest = DispatchRequest(),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.PRODUCTION)),
) -> Dispatch:
    inv = get_invoice(db, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    try:
        return dispatch_invoice(
            db,
            inv,
            user,
            dispatch_date=payload.dispatch_date,
            notes=payload.notes,
        )
    except InsufficientStockError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{invoice_id}/cancel", response_model=CreditNoteRead)
def post_cancel_invoice(
    invoice_id: int,
    payload: CancelInvoiceRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> CreditNote:
    inv = get_invoice(db, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    try:
        return cancel_invoice(
            db,
            inv,
            admin_user,
            reason=payload.reason,
            credit_note_date=payload.credit_note_date,
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{invoice_id}/share-links", response_model=InvoiceShareLinks)
def get_invoice_share_links(
    invoice_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN,
            UserRole.ACCOUNTANT,
            UserRole.OWNER,
            UserRole.SALESMAN,
        )
    ),
) -> InvoiceShareLinks:
    inv = get_invoice(db, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")

    base_url = str(request.base_url).rstrip("/")
    pdf_url = f"{base_url}/invoices/{inv.id}/pdf"
    text_msg = (
        f"Tax Invoice {inv.invoice_number} for {inv.customer_name} - "
        f"Amount Rs.{inv.grand_total}. Download PDF: {pdf_url}"
    )
    whatsapp_link = f"https://wa.me/?text={quote(text_msg)}"
    subject = f"Tax Invoice {inv.invoice_number} - {inv.customer_name}"
    mailto_link = f"mailto:?subject={quote(subject)}&body={quote(text_msg)}"

    return InvoiceShareLinks(
        invoice_id=inv.id,
        invoice_number=inv.invoice_number,
        pdf_url=pdf_url,
        whatsapp_link=whatsapp_link,
        mailto_link=mailto_link,
    )


@router.get("/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ADMIN,
            UserRole.ACCOUNTANT,
            UserRole.OWNER,
            UserRole.SALESMAN,
        )
    ),
) -> StreamingResponse:
    inv = get_invoice(db, invoice_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if current_user.role == UserRole.SALESMAN:
        if inv.order is None or inv.order.salesman_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized for this invoice")

    cfg = db.scalar(select(AppSettings).limit(1))
    pdf_bytes = generate_invoice_pdf(inv, cfg)
    safe_num = inv.invoice_number.replace("/", "_")
    return StreamingResponse(
        BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="invoice_{safe_num}.pdf"'
        },
    )
