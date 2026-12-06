from collections.abc import Generator
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.seed import seed_database


def _ensure_test_database(test_db_url: str) -> None:
    """Create the Postgres test database if it does not already exist."""
    url = make_url(test_db_url)
    db_name = url.database
    admin_url = url.set(database="postgres")
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    try:
        with admin_engine.connect() as conn:
            exists = conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": db_name},
            )
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    finally:
        admin_engine.dispose()


@pytest.fixture(scope="session")
def test_engine():
    test_db_url = os.environ.get("TEST_DATABASE_URL", settings.TEST_DATABASE_URL)
    _ensure_test_database(test_db_url)

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_db_url)
    os.environ["DATABASE_URL"] = test_db_url
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(test_db_url, pool_pre_ping=True, future=True)
    yield engine
    engine.dispose()


@pytest.fixture()
def db(test_engine) -> Generator[Session, None, None]:
    """Provide a clean seeded PostgreSQL session per test."""
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    with test_engine.begin() as conn:
        # TRUNCATE does not fire row-level BEFORE DELETE triggers on append-only tables.
        conn.execute(
            text(
                """
                TRUNCATE TABLE
                    audit_log,
                    payment_allocations,
                    payments,
                    credit_notes,
                    dispatch_lines,
                    dispatches,
                    invoice_lines,
                    invoices,
                    order_lines,
                    orders,
                    fy_counters,
                    stock_ledger,
                    stock_adjustments,
                    cost_entries,
                    production_consumption,
                    production_runs,
                    purchase_lines,
                    purchases,
                    bom_lines,
                    boms,
                    price_list,
                    unit_conversions,
                    items,
                    units,
                    customers,
                    suppliers,
                    app_settings,
                    users
                RESTART IDENTITY CASCADE
                """
            )
        )

    session = TestingSessionLocal()
    try:
        seed_database(session)
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def auth_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post(
        "/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
