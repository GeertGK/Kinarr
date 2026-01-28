"""Notification model for user notifications."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Notification(Base):
    """Notification records for the notification center."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Notification type: info, success, warning, error
    level: Mapped[str] = mapped_column(String(20), default="info")

    # Category: file_processed, match_pending, error, system
    category: Mapped[str] = mapped_column(String(50), index=True)

    # Content
    title: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)

    # Link to related entity (optional)
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(nullable=True)

    # Status
    read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # External notification status
    email_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    webhook_sent: Mapped[bool] = mapped_column(Boolean, default=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), index=True
    )

    def __repr__(self) -> str:
        return f"<Notification(id={self.id}, title='{self.title}')>"
