"""Queue vector cleanup and backfill completed documents into Qdrant."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b4a6d20c9e13"
down_revision: str | Sequence[str] | None = "8a40d3c739ef"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vector_cleanups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_base_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.String(500), nullable=True),
        sa.Column(
            "available_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vector_cleanups")),
    )
    op.create_index("ix_vector_cleanups_available_at", "vector_cleanups", ["available_at"])
    op.execute(
        """
        WITH documents_to_index AS (
            UPDATE documents
            SET status = 'queued', updated_at = now()
            WHERE status = 'completed' AND jsonb_typeof(extracted_content) = 'object'
            RETURNING id
        )
        INSERT INTO ingestion_jobs (id, document_id, status, attempts, max_attempts)
        SELECT gen_random_uuid(), id, 'queued', 0, 3
        FROM documents_to_index
        """
    )


def downgrade() -> None:
    op.drop_index("ix_vector_cleanups_available_at", table_name="vector_cleanups")
    op.drop_table("vector_cleanups")
