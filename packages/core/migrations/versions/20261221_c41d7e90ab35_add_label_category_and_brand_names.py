"""add label category and brand names

Revision ID: c41d7e90ab35
Revises: bf26782220ef
Create Date: 2026-12-21 14:25:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c41d7e90ab35"
down_revision: str | Sequence[str] | None = "bf26782220ef"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "medications",
        sa.Column("brand_names", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
    )
    op.add_column("label_versions", sa.Column("category", sa.Text(), nullable=True))
    # The first code in a label is its document type. An unknown type stays empty, and
    # then the migration stops instead of guessing.
    op.execute(
        """
        UPDATE label_versions
        SET category = CASE substring(
            convert_from(source_xml, 'UTF8') FROM '<code[^>]*code="([^"]+)"'
        )
            WHEN '34391-3' THEN 'prescription'
            WHEN '34390-5' THEN 'otc'
        END
        """
    )
    op.alter_column("label_versions", "category", nullable=False)
    op.create_check_constraint(
        op.f("ck_label_versions_category_known"),
        "label_versions",
        "category IN ('prescription', 'otc')",
    )


def downgrade() -> None:
    op.drop_column("label_versions", "category")
    op.drop_column("medications", "brand_names")
