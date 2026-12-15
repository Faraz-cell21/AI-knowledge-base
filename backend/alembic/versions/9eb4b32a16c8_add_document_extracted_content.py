"""Add normalized extraction results to documents."""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "9eb4b32a16c8"
down_revision: str | Sequence[str] | None = "df6685d60764"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("extracted_content", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "extracted_content")
