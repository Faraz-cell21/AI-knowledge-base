from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class VectorCleanup(UUIDPrimaryKeyMixin, Base):
    """A committed deletion to replay against Qdrant, even after its SQL rows are gone."""

    __tablename__ = "vector_cleanups"

    knowledge_base_id: Mapped[UUID] = mapped_column(nullable=False)
    document_id: Mapped[UUID | None]
    version: Mapped[str | None] = mapped_column(String(500))
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
