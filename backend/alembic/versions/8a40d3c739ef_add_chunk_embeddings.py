"""Store local embeddings and queue existing documents for backfill."""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "8a40d3c739ef"
down_revision: str | Sequence[str] | None = "291ad8c8dd80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("document_chunks", sa.Column("embedding", postgresql.JSONB(), nullable=True))
    op.add_column("document_chunks", sa.Column("embedding_model", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_document_chunks_embedding_model_pair"),
        "document_chunks",
        "(embedding IS NULL) = (embedding_model IS NULL)",
    )
    op.execute(
        """
        WITH documents_to_embed AS (
            UPDATE documents
            SET status = 'queued', updated_at = now()
            WHERE status = 'completed' AND jsonb_typeof(extracted_content) = 'object'
            RETURNING id
        )
        INSERT INTO ingestion_jobs (id, document_id, status, attempts, max_attempts)
        SELECT gen_random_uuid(), id, 'queued', 0, 3
        FROM documents_to_embed
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_document_chunks_embedding_model_pair"), "document_chunks", type_="check"
    )
    op.drop_column("document_chunks", "embedding_model")
    op.drop_column("document_chunks", "embedding")
