"""Monitored folder model for source directories."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.library_item import LibraryItem


class MonitoredFolder(Base):
    """A folder being monitored for new media files."""

    __tablename__ = "monitored_folders"

    id: Mapped[int] = mapped_column(primary_key=True)
    path: Mapped[str] = mapped_column(String(1024), unique=True, index=True)

    # Link to library item (optional - can be assigned later)
    library_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_items.id", ondelete="SET NULL"),
        nullable=True
    )

    # Monitoring settings
    enabled: Mapped[bool] = mapped_column(default=True)
    recursive: Mapped[bool] = mapped_column(default=True)

    # Processing options
    delete_after_processing: Mapped[bool] = mapped_column(default=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    last_scan_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    # Relationships
    library_item: Mapped["LibraryItem | None"] = relationship(
        back_populates="monitored_folders"
    )

    def __repr__(self) -> str:
        return f"<MonitoredFolder(id={self.id}, path='{self.path}')>"
