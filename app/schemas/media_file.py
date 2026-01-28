"""Media file schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class GeminiSuggestion(BaseModel):
    """Gemini AI classification suggestion."""

    type: str = "tv_show"  # 'tv_show' or 'movie'
    show_name: str = ""
    season_name: str | None = None
    season_number: int | None = None
    episode_number: int | None = None
    episode_title: str | None = None
    part_number: int | None = None
    tags: list[str] = []
    confidence: float = 0.0
    reasoning: str = ""


class AlternativeMatch(BaseModel):
    """An alternative match suggestion."""

    library_item_id: int | None = None
    library_item_name: str | None = None
    season_id: int | None = None
    season_number: int | None = None
    confidence: float
    reason: str | None = None


class SuggestedMatch(BaseModel):
    """Suggested match for a pending file."""

    library_item_id: int | None = None
    library_item_name: str | None = None
    season_id: int | None = None
    season_number: int | None = None
    episode_number: int | None = None
    part_number: int | None = None
    title: str | None = None
    gemini_suggestion: GeminiSuggestion | None = None


class MediaFileResponse(BaseModel):
    """Schema for media file responses."""

    id: int
    library_item_id: int | None = None
    library_item_name: str | None = None
    season_id: int | None = None
    season_number: int | None = None

    # Source info
    source_path: str
    original_filename: str

    # Destination info
    destination_path: str | None = None
    new_filename: str | None = None
    file_exists: bool = True  # Whether the physical file exists on disk

    # Content info
    episode_number: int | None = None
    part_number: int | None = None
    title: str | None = None
    year: int | None = None

    # File metadata
    file_size: int
    file_extension: str
    duration_seconds: int | None = None

    # Generated assets
    screenshot_paths: list[str] = []
    nfo_path: str | None = None

    # Processing
    status: str
    confidence: float
    matched_by: str | None = None
    match_reason: str | None = None

    # Suggestions for pending files
    suggested_match: SuggestedMatch | None = None
    alternatives: list[AlternativeMatch] = []

    # Timestamps
    created_at: datetime
    processed_at: datetime | None = None

    model_config = {"from_attributes": True}


class MediaFileListResponse(BaseModel):
    """Schema for media file list responses."""

    items: list[MediaFileResponse]
    total: int


class BulkAssignRequest(BaseModel):
    """Schema for bulk assigning files to a library item."""

    file_ids: list[int]
    library_item_id: int
    season_id: int | None = None
    auto_episode_numbers: bool = True  # Auto-assign episode numbers for TV shows


class MoveSeasonRequest(BaseModel):
    """Schema for moving a file to a different season."""

    season_id: int
    new_episode_number: int | None = None


class FileEpisodeAssignment(BaseModel):
    """Episode assignment for a single file."""
    file_id: int
    episode_number: int | None = None
    season_id: int | None = None
    season_number: int | None = None  # Used when season needs to be created
    season_name: str | None = None  # Used when season needs to be created


class SeasonToCreateForApprove(BaseModel):
    """Season to create when approving files to existing library item."""
    season_number: int
    season_name: str | None = None
    file_ids: list[int]


class BulkDecideRequest(BaseModel):
    """Schema for bulk approving/rejecting pending files."""

    file_ids: list[int]
    action: Literal["approve", "reject"]

    # For approve action - override suggested values
    library_item_id: int | None = None
    season_id: int | None = None
    auto_episode_numbers: bool = True

    # Optional: per-file episode assignments
    file_assignments: list[FileEpisodeAssignment] | None = None

    # Optional: seasons to create (for adding to existing library items)
    seasons_to_create: list[SeasonToCreateForApprove] | None = None


class SeasonToCreate(BaseModel):
    """Schema for a season to create with file assignments."""

    number: int = Field(ge=1)
    name: str | None = None
    file_ids: list[int]


class CreateItemFromFileRequest(BaseModel):
    """Schema for creating a new library item from pending files."""

    file_ids: list[int]
    name: str = Field(..., min_length=1, max_length=255)
    item_type: Literal["movie", "tv_show"]
    year: int | None = Field(default=None, ge=1900, le=2100)
    regex_pattern: str | None = None  # Auto-generate from filename if not provided
    seasons: list[SeasonToCreate] | None = None  # For TV shows with multiple seasons


class MediaFileUpdate(BaseModel):
    """Schema for updating a media file."""

    library_item_id: int | None = None
    season_id: int | None = None
    episode_number: int | None = None
    part_number: int | None = None
    title: str | None = None
    year: int | None = None
