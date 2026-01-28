"""Library item model for organizing media (movies and TV shows)."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.media_file import MediaFile
    from app.models.monitored_folder import MonitoredFolder
    from app.models.season import Season


class LibraryItem(Base):
    """A library item represents either a Movie or TV Show."""

    __tablename__ = "library_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    # Item type: 'movie' or 'tv_show'
    item_type: Mapped[str] = mapped_column(String(20), index=True)

    # Regex patterns for matching files (JSON array of regex strings)
    regex_patterns: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Destination path (auto-generated based on name and type)
    destination_path: Mapped[str] = mapped_column(String(1024))

    # Metadata
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Folder name (if different from default Jellyfin format)
    folder_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Jellyfin artwork paths (stored in item folder)
    # poster.jpg - main poster
    # backdrop.jpg - background image
    cover_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    backdrop_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Auto-processing settings
    auto_process: Mapped[bool] = mapped_column(default=True)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.6)

    # Generation settings
    generate_screenshots: Mapped[bool] = mapped_column(default=True)
    generate_nfo: Mapped[bool] = mapped_column(default=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    files: Mapped[list["MediaFile"]] = relationship(
        back_populates="library_item", cascade="all, delete-orphan"
    )
    seasons: Mapped[list["Season"]] = relationship(
        back_populates="library_item", cascade="all, delete-orphan"
    )
    monitored_folders: Mapped[list["MonitoredFolder"]] = relationship(
        back_populates="library_item"
    )

    @property
    def effective_folder_name(self) -> str:
        """Get the folder name to use for this item (Jellyfin format)."""
        if self.folder_name:
            return self.folder_name
        # Jellyfin format: "Name (Year)"
        if self.year:
            return f"{self.name} ({self.year})"
        return self.name

    def __repr__(self) -> str:
        return f"<LibraryItem(id={self.id}, name='{self.name}', type='{self.item_type}')>"
