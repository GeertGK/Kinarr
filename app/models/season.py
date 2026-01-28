"""Season model for TV-style organization."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.library_item import LibraryItem
    from app.models.media_file import MediaFile


class Season(Base):
    """A season within a TV show library item."""

    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Season number
    season_number: Mapped[int] = mapped_column(Integer)

    # Library item this season belongs to (TV show)
    library_item_id: Mapped[int] = mapped_column(
        ForeignKey("library_items.id", ondelete="CASCADE"),
        index=True
    )

    # Season metadata
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)  # e.g., "Season 1" or custom name

    # Folder name (defaults to "Season XX")
    folder_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Jellyfin artwork paths (stored in season folder)
    # cover.jpg - season poster
    # backdrop.webp - season background
    cover_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    backdrop_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    # Relationships
    library_item: Mapped["LibraryItem"] = relationship(back_populates="seasons")
    files: Mapped[list["MediaFile"]] = relationship(back_populates="season")

    @property
    def effective_folder_name(self) -> str:
        """Get the folder name to use for this season."""
        if self.folder_name:
            return self.folder_name
        return f"Season {self.season_number:02d}"

    def __repr__(self) -> str:
        return f"<Season(id={self.id}, library_item_id={self.library_item_id}, number={self.season_number})>"
