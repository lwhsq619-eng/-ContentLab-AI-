"""Backfill credit accounts and add generation request idempotency keys.

Revision ID: 0003_request_idempotency
Revises: 0002_business_modules
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_request_idempotency"
down_revision: Union[str, None] = "0002_business_modules"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("INSERT INTO credit_accounts (user_id, balance) SELECT id, 0 FROM users")
    )
    op.add_column("ai_jobs", sa.Column("request_key", sa.String(length=100), nullable=True))
    op.add_column("product_pages", sa.Column("request_key", sa.String(length=100), nullable=True))
    if connection.dialect.name == "mysql":
        connection.execute(sa.text("UPDATE ai_jobs SET request_key = CONCAT('legacy-job-', id)"))
        connection.execute(sa.text("UPDATE product_pages SET request_key = CONCAT('legacy-page-', id)"))
    else:
        connection.execute(sa.text("UPDATE ai_jobs SET request_key = 'legacy-job-' || id"))
        connection.execute(sa.text("UPDATE product_pages SET request_key = 'legacy-page-' || id"))
    with op.batch_alter_table("ai_jobs") as batch:
        batch.alter_column("request_key", existing_type=sa.String(length=100), nullable=False)
        batch.create_unique_constraint("uq_ai_jobs_user_request_key", ["user_id", "request_key"])
    with op.batch_alter_table("product_pages") as batch:
        batch.alter_column("request_key", existing_type=sa.String(length=100), nullable=False)
        batch.create_unique_constraint("uq_product_pages_user_request_key", ["user_id", "request_key"])


def downgrade() -> None:
    with op.batch_alter_table("product_pages") as batch:
        batch.drop_constraint("uq_product_pages_user_request_key", type_="unique")
        batch.drop_column("request_key")
    with op.batch_alter_table("ai_jobs") as batch:
        batch.drop_constraint("uq_ai_jobs_user_request_key", type_="unique")
        batch.drop_column("request_key")

