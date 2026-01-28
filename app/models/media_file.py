"""Media file model for tracking source and processed files."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.library_item import LibraryItem
    from app.models.season import Season


class MediaFile(Base):
    """A media file tracked by the system (pending, matched, or processed)."""

    __tablename__ = "media_files"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Library item (nullable for pending files)
    library_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_items.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    # Season (for TV shows only)
    season_id: Mapped[int | None] = mapped_column(
        ForeignKey("seasons.id", ondelete="SET NULL"),
        nullable=True
    )

    # Source file info
    source_path: Mapped[str] = mapped_column(String(1024), index=True)
    original_filename: Mapped[str] = mapped_column(String(512))

    # Destination info (null for pending files)
    destination_path: Mapped[str | None] = mapped_column(String(1024), nullable=True, index=True)
    new_filename: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Content info
    episode_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    part_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # File metadata
    file_size: Mapped[int] = mapped_column(BigInteger)
    file_extension: Mapped[str] = mapped_column(String(20))
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Generated assets (JSON arrays)
    screenshot_paths: Mapped[str | None] = mapped_column(Text, nullable=True)
    nfo_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Processing status: 'pending', 'matched', 'processed', 'rejected'
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)

    # Matching info
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    matched_by: Mapped[str | None] = mapped_column(String(50), nullable=True)  # regex, manual
    match_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Suggested match for pending files (JSON with suggested library_item_id, season_id, etc.)
    suggested_match: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Alternative suggestions (JSON array of alternative matches)
    alternatives: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationships
    library_item: Mapped["LibraryItem | None"] = relationship(back_populates="files")
    season: Mapped["Season | None"] = relationship(back_populates="files")

    def __repr__(self) -> str:
        return f"<MediaFile(id={self.id}, filename='{self.original_filename}', status='{self.status}')>"
