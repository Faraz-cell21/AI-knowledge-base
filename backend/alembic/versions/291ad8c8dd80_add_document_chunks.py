"""Store document chunks and queue existing extractions for chunking."""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "291ad8c8dd80"
down_revision: str | Sequence[str] | None = "9eb4b32a16c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("metadata", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(
            "chunk_index >= 0", name=op.f("ck_document_chunks_nonnegative_chunk_index")
        ),
        sa.CheckConstraint("length(text) > 0", name=op.f("ck_document_chunks_nonempty_text")),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name=op.f("fk_document_chunks_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_chunks")),
        sa.UniqueConstraint(
            "document_id", "chunk_index", name=op.f("uq_document_chunks_document_id")
        ),
    )
    op.execute(
        """
        WITH documents_to_chunk AS (
            UPDATE documents
            SET status = 'queued', updated_at = now()
            WHERE status = 'completed' AND jsonb_typeof(extracted_content) = 'object'
            RETURNING id
        )
        INSERT INTO ingestion_jobs (id, document_id, status, attempts, max_attempts)
        SELECT gen_random_uuid(), id, 'queued', 0, 3
        FROM documents_to_chunk
        """
    )


def downgrade() -> None:
    op.execute("UPDATE documents SET chunk_count = 0 WHERE chunk_count <> 0")
    op.drop_table("document_chunks")
