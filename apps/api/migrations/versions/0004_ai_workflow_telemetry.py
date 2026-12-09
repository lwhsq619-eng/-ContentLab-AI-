"""Persist workflow steps and link product pages to jobs.

Revision ID: 0004_ai_workflow_telemetry
Revises: 0003_request_idempotency
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_ai_workflow_telemetry"
down_revision: Union[str, None] = "0003_request_idempotency"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ai_jobs", sa.Column("current_step", sa.String(length=100), nullable=True))
    op.add_column("ai_jobs", sa.Column("progress", sa.Integer(), server_default="0", nullable=False))
    op.add_column("ai_jobs", sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False))
    if op.get_bind().dialect.name == "mysql":
        op.add_column("ai_jobs", sa.Column("steps", sa.JSON(), nullable=True))
        op.get_bind().execute(sa.text("UPDATE ai_jobs SET steps = JSON_ARRAY() WHERE steps IS NULL"))
        op.alter_column("ai_jobs", "steps", existing_type=sa.JSON(), nullable=False)
    else:
        op.add_column("ai_jobs", sa.Column("steps", sa.JSON(), server_default="[]", nullable=False))
    op.add_column("ai_jobs", sa.Column("provider", sa.String(length=100), nullable=True))
    op.add_column("ai_jobs", sa.Column("result_url", sa.String(length=1000), nullable=True))
    op.add_column("ai_jobs", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ai_jobs", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("product_pages") as batch:
        batch.add_column(sa.Column("job_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_product_pages_job_id_ai_jobs",
            "ai_jobs",
            ["job_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_unique_constraint("uq_product_pages_job_id", ["job_id"])


def downgrade() -> None:
    op.drop_constraint("uq_product_pages_job_id", "product_pages", type_="unique")
    op.drop_constraint("fk_product_pages_job_id_ai_jobs", "product_pages", type_="foreignkey")
    op.drop_column("product_pages", "job_id")
    for column in ("completed_at", "started_at", "result_url", "provider", "steps", "attempt_count", "progress", "current_step"):
        op.drop_column("ai_jobs", column)
