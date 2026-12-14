import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy import Enum as SQLAlchemyEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import IngestionJobStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.document import Document


class IngestionJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ingestion_jobs"

    __table_args__ = (
        CheckConstraint(
            "attempts >= 0",
            name="nonnegative_attempts",
        ),
        CheckConstraint(
            "max_attempts > 0",
            name="positive_max_attempts",
        ),
        Index(
            "ix_ingestion_jobs_document_created_at",
            "document_id",
            "created_at",
        ),
        Index(
            "ix_ingestion_jobs_status_created_at",
            "status",
            "created_at",
        ),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )

    status: Mapped[IngestionJobStatus] = mapped_column(
        SQLAlchemyEnum(
            IngestionJobStatus,
            name="ingestion_job_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=IngestionJobStatus.QUEUED,
        nullable=False,
    )

    task_id: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True,
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    max_attempts: Mapped[int] = mapped_column(
        Integer,
        default=3,
        nullable=False,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    document: Mapped["Document"] = relationship(
        back_populates="ingestion_jobs",
    )
