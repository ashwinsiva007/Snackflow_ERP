"""Initial schema: masters, BOMs, purchases, production, stock_ledger, audit_log, view & triggers.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=120), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("username"),
        sa.CheckConstraint(
            "role IN ('salesman', 'admin', 'production', 'accountant', 'owner')",
            name="ck_users_role",
        ),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "app_settings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("company_name", sa.String(length=150), nullable=False),
        sa.Column("company_state", sa.String(length=64), nullable=False),
        sa.Column("company_state_code", sa.String(length=4), nullable=False),
        sa.Column("company_gstin", sa.String(length=15), nullable=False),
        sa.Column(
            "variance_tolerance_percent",
            sa.Numeric(precision=6, scale=3),
            server_default="3.000",
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("entity", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("before_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_log_entity", "audit_log", ["entity"])
    op.create_index("ix_audit_log_entity_id", "audit_log", ["entity_id"])
    op.create_index("ix_audit_log_timestamp", "audit_log", ["timestamp"])
    op.create_index("ix_audit_log_user_id", "audit_log", ["user_id"])

    op.create_table(
        "units",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=24), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )

    op.create_table(
        "items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sku", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("item_type", sa.String(length=24), nullable=False),
        sa.Column("base_unit_id", sa.Integer(), nullable=False),
        sa.Column("hsn_code", sa.String(length=16), nullable=True),
        sa.Column(
            "gst_percent",
            sa.Numeric(precision=5, scale=2),
            server_default="0.00",
            nullable=False,
        ),
        sa.Column(
            "reorder_level",
            sa.Numeric(precision=14, scale=3),
            server_default="0.000",
            nullable=False,
        ),
        sa.Column("selling_price", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("product_family", sa.String(length=64), nullable=True),
        sa.Column(
            "pack_size_factor",
            sa.Numeric(precision=14, scale=6),
            server_default="1.000000",
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "item_type IN ('RAW', 'PACKAGING', 'FINISHED')", name="ck_items_type"
        ),
        sa.ForeignKeyConstraint(["base_unit_id"], ["units.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("sku"),
    )
    op.create_index("ix_items_item_type", "items", ["item_type"])
    op.create_index("ix_items_product_family", "items", ["product_family"])

    op.create_table(
        "unit_conversions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("from_unit_id", sa.Integer(), nullable=False),
        sa.Column("to_unit_id", sa.Integer(), nullable=False),
        sa.Column("factor", sa.Numeric(precision=14, scale=6), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=True),
        sa.CheckConstraint("factor > 0", name="ck_unit_conv_factor_pos"),
        sa.ForeignKeyConstraint(["from_unit_id"], ["units.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"]),
        sa.ForeignKeyConstraint(["to_unit_id"], ["units.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_unit_conversion_global",
        "unit_conversions",
        ["from_unit_id", "to_unit_id"],
        unique=True,
        postgresql_where=sa.text("item_id IS NULL"),
    )
    op.create_index(
        "uq_unit_conversion_item",
        "unit_conversions",
        ["from_unit_id", "to_unit_id", "item_id"],
        unique=True,
        postgresql_where=sa.text("item_id IS NOT NULL"),
    )

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("gstin", sa.String(length=15), nullable=True),
        sa.Column("state", sa.String(length=64), nullable=False),
        sa.Column("state_code", sa.String(length=4), nullable=False),
        sa.Column("customer_type", sa.String(length=24), nullable=False),
        sa.Column("phone", sa.String(length=24), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("salesman_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "customer_type IN ('RETAILER', 'DISTRIBUTOR')", name="ck_customers_type"
        ),
        sa.ForeignKeyConstraint(["salesman_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "suppliers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("gstin", sa.String(length=15), nullable=True),
        sa.Column("state", sa.String(length=64), nullable=True),
        sa.Column("state_code", sa.String(length=4), nullable=True),
        sa.Column("phone", sa.String(length=24), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "price_list",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=True),
        sa.Column("price", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_price_list_default",
        "price_list",
        ["item_id"],
        unique=True,
        postgresql_where=sa.text("customer_id IS NULL"),
    )
    op.create_index(
        "uq_price_list_customer",
        "price_list",
        ["item_id", "customer_id"],
        unique=True,
        postgresql_where=sa.text("customer_id IS NOT NULL"),
    )

    op.create_table(
        "boms",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("product_family", sa.String(length=64), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("batch_yield_packets", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["product_id"], ["items.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("product_family"),
    )
    op.create_index("ix_boms_product_family", "boms", ["product_family"], unique=True)

    op.create_table(
        "bom_lines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bom_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("qty", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("basis", sa.String(length=24), server_default="PER_BATCH", nullable=False),
        sa.CheckConstraint("basis IN ('PER_BATCH', 'PER_PACKET')", name="ck_bom_line_basis"),
        sa.ForeignKeyConstraint(["bom_id"], ["boms.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"]),
        sa.ForeignKeyConstraint(["unit_id"], ["units.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("bom_id", "item_id", name="uq_bom_line_item"),
    )
    op.create_index("ix_bom_lines_bom_id", "bom_lines", ["bom_id"])

    op.create_table(
        "purchases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("purchase_number", sa.String(length=48), nullable=False),
        sa.Column("supplier_id", sa.Integer(), nullable=False),
        sa.Column("purchase_date", sa.Date(), nullable=False),
        sa.Column("invoice_ref", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("total_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("purchase_number"),
    )

    op.create_table(
        "purchase_lines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("purchase_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("input_qty", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("input_unit_id", sa.Integer(), nullable=False),
        sa.Column("base_qty", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("rate", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.ForeignKeyConstraint(["input_unit_id"], ["units.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"]),
        sa.ForeignKeyConstraint(["purchase_id"], ["purchases.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_purchase_lines_purchase_id", "purchase_lines", ["purchase_id"])

    op.create_table(
        "production_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_number", sa.String(length=48), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("bom_id", sa.Integer(), nullable=False),
        sa.Column("batches", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("expected_output", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("actual_output", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column(
            "damaged_pouches",
            sa.Numeric(precision=14, scale=3),
            server_default="0.000",
            nullable=False,
        ),
        sa.Column("yield_variance_pct", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("yield_flagged", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("tolerance_percent", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column(
            "run_date",
            sa.Date(),
            server_default=sa.text("CURRENT_DATE"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["bom_id"], ["boms.id"]),
        sa.ForeignKeyConstraint(["product_id"], ["items.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_number"),
    )

    op.create_table(
        "production_consumption",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("production_run_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("planned_qty", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("actual_qty", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("variance_pct", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("flagged", sa.Boolean(), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"]),
        sa.ForeignKeyConstraint(["production_run_id"], ["production_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("production_run_id", "item_id", name="uq_prod_consumption_run_item"),
    )
    op.create_index(
        "ix_production_consumption_production_run_id",
        "production_consumption",
        ["production_run_id"],
    )

    op.create_table(
        "cost_entries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("production_run_id", sa.Integer(), nullable=False),
        sa.Column("cost_type", sa.String(length=24), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "cost_type IN ('LABOUR', 'GAS_POWER', 'OTHER')", name="ck_cost_entries_type"
        ),
        sa.ForeignKeyConstraint(["production_run_id"], ["production_runs.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cost_entries_production_run_id", "cost_entries", ["production_run_id"])

    op.create_table(
        "stock_adjustments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("adjustment_number", sa.String(length=48), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("qty_delta", sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column("rate", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("adjustment_number"),
    )

    op.create_table(
        "stock_ledger",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column(
            "tx_date",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column(
            "qty_in",
            sa.Numeric(precision=14, scale=3),
            server_default="0.000",
            nullable=False,
        ),
        sa.Column(
            "qty_out",
            sa.Numeric(precision=14, scale=3),
            server_default="0.000",
            nullable=False,
        ),
        sa.Column(
            "rate",
            sa.Numeric(precision=14, scale=4),
            server_default="0.0000",
            nullable=False,
        ),
        sa.Column(
            "avg_rate_after",
            sa.Numeric(precision=14, scale=4),
            server_default="0.0000",
            nullable=False,
        ),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("qty_in >= 0", name="ck_stock_ledger_qty_in_nonneg"),
        sa.CheckConstraint("qty_out >= 0", name="ck_stock_ledger_qty_out_nonneg"),
        sa.CheckConstraint(
            "(qty_in > 0 AND qty_out = 0) OR (qty_out > 0 AND qty_in = 0)",
            name="ck_stock_ledger_single_direction",
        ),
        sa.CheckConstraint(
            "source_type IN ('PURCHASE', 'PRODUCTION_ISSUE', 'PRODUCTION_OUTPUT', "
            "'PRODUCTION_WASTE', 'DISPATCH', 'ADJUSTMENT', 'CREDIT_NOTE', 'OPENING')",
            name="ck_stock_ledger_source_type",
        ),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stock_ledger_item_date", "stock_ledger", ["item_id", "tx_date", "id"])
    op.create_index("ix_stock_ledger_source_id", "stock_ledger", ["source_id"])
    op.create_index("ix_stock_ledger_source_type", "stock_ledger", ["source_type"])

    # SQL view exposing derived stock balances (never stored)
    op.execute(
        """
        CREATE OR REPLACE VIEW stock_balances AS
        SELECT
            i.id AS item_id,
            i.sku,
            i.name,
            i.item_type,
            u.code AS base_unit,
            COALESCE(SUM(sl.qty_in), 0)::NUMERIC(14, 3) AS total_in,
            COALESCE(SUM(sl.qty_out), 0)::NUMERIC(14, 3) AS total_out,
            (COALESCE(SUM(sl.qty_in), 0) - COALESCE(SUM(sl.qty_out), 0))::NUMERIC(14, 3) AS balance
        FROM items i
        JOIN units u ON u.id = i.base_unit_id
        LEFT JOIN stock_ledger sl ON sl.item_id = i.id
        GROUP BY i.id, i.sku, i.name, i.item_type, u.code;
        """
    )

    # DB-level immutability enforcement for append-only tables
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_append_only_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only: % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_stock_ledger_immutable
        BEFORE UPDATE OR DELETE ON stock_ledger
        FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_audit_log_immutable
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_audit_log_immutable ON audit_log;")
    op.execute("DROP TRIGGER IF EXISTS trg_stock_ledger_immutable ON stock_ledger;")
    op.execute("DROP FUNCTION IF EXISTS prevent_append_only_mutation();")
    op.execute("DROP VIEW IF EXISTS stock_balances;")

    op.drop_index("ix_stock_ledger_source_type", table_name="stock_ledger")
    op.drop_index("ix_stock_ledger_source_id", table_name="stock_ledger")
    op.drop_index("ix_stock_ledger_item_date", table_name="stock_ledger")
    op.drop_table("stock_ledger")
    op.drop_table("stock_adjustments")
    op.drop_index("ix_cost_entries_production_run_id", table_name="cost_entries")
    op.drop_table("cost_entries")
    op.drop_index(
        "ix_production_consumption_production_run_id",
        table_name="production_consumption",
    )
    op.drop_table("production_consumption")
    op.drop_table("production_runs")
    op.drop_index("ix_purchase_lines_purchase_id", table_name="purchase_lines")
    op.drop_table("purchase_lines")
    op.drop_table("purchases")
    op.drop_index("ix_bom_lines_bom_id", table_name="bom_lines")
    op.drop_table("bom_lines")
    op.drop_index("ix_boms_product_family", table_name="boms")
    op.drop_table("boms")
    op.drop_index("uq_price_list_customer", table_name="price_list")
    op.drop_index("uq_price_list_default", table_name="price_list")
    op.drop_table("price_list")
    op.drop_table("suppliers")
    op.drop_table("customers")
    op.drop_index("uq_unit_conversion_item", table_name="unit_conversions")
    op.drop_index("uq_unit_conversion_global", table_name="unit_conversions")
    op.drop_table("unit_conversions")
    op.drop_index("ix_items_product_family", table_name="items")
    op.drop_index("ix_items_item_type", table_name="items")
    op.drop_table("items")
    op.drop_table("units")
    op.drop_index("ix_audit_log_user_id", table_name="audit_log")
    op.drop_index("ix_audit_log_timestamp", table_name="audit_log")
    op.drop_index("ix_audit_log_entity_id", table_name="audit_log")
    op.drop_index("ix_audit_log_entity", table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_table("app_settings")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_table("users")
