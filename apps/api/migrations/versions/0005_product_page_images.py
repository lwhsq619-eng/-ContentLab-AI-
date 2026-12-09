"""Add product page image gallery.

Revision ID: 0005_product_page_images
Revises: 0004_ai_workflow_telemetry
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_product_page_images"
down_revision: Union[str, None] = "0004_ai_workflow_telemetry"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("product_pages", sa.Column("image_paths", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("product_pages", "image_paths")
