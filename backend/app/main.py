from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routes import (
    audit,
    auth,
    dashboard,
    invoices,
    masters,
    orders,
    payments,
    production,
    purchases,
    reports,
    stock,
)
from app.core.config import settings
from app.core.database import get_db

app = FastAPI(
    title=settings.APP_NAME,
    version="0.3.0",
    description="Order-to-Audit ERP for South Indian snack manufacturing",
)

cors_origins = [
    origin.strip()
    for origin in settings.CORS_ORIGINS.split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(masters.router)
app.include_router(purchases.router)
app.include_router(production.router)
app.include_router(stock.router)
app.include_router(orders.router)
app.include_router(invoices.router)
app.include_router(payments.router)
app.include_router(reports.router)
app.include_router(dashboard.router)
app.include_router(audit.router)


@app.api_route("/health", methods=["GET", "HEAD"], tags=["health"])
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify API and PostgreSQL database connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
    return {"status": "ok", "db": "ok"}
