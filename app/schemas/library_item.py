"""Library item schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LibraryItemCreate(BaseModel):
    """Schema for creating a library item."""

    name: str = Field(..., min_length=1, max_length=255)
    item_type: Literal["movie", "tv_show"]
    regex_patterns: list[str] = []
    year: int | None = Field(default=None, ge=1900, le=2100)
    description: str | None = None
    folder_name: str | None = None
    auto_process: bool = True
    confidence_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    generate_screenshots: bool = True
    generate_nfo: bool = True


class LibraryItemUpdate(BaseModel):
    """Schema for updating a library item."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    regex_patterns: list[str] | None = None
    year: int | None = Field(default=None, ge=1900, le=2100)
    description: str | None = None
    folder_name: str | None = None
    auto_process: bool | None = None
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    generate_screenshots: bool | None = None
    generate_nfo: bool | None = None


class SeasonSummary(BaseModel):
    """Brief season info for library item responses."""

    id: int
    season_number: int
    name: str | None = None
    folder_name: str | None = None
    file_count: int = 0


class LibraryItemResponse(BaseModel):
    """Schema for library item responses."""

    id: int
    name: str
    item_type: Literal["movie", "tv_show"]
    regex_patterns: list[str] = []
    destination_path: str
    year: int | None = None
    description: str | None = None
    folder_name: str | None = None
    cover_path: str | None = None
    backdrop_path: str | None = None
    auto_process: bool
    confidence_threshold: float
    generate_screenshots: bool
    generate_nfo: bool
    created_at: datetime
    updated_at: datetime
    file_count: int = 0
    pending_count: int = 0
    seasons: list[SeasonSummary] = []

    model_config = {"from_attributes": True}


class LibraryItemListResponse(BaseModel):
    """Schema for library item list responses."""

    items: list[LibraryItemResponse]
    total: int


class SeasonCreate(BaseModel):
    """Schema for creating a season."""

    season_number: int = Field(..., ge=0)
    name: str | None = None
    folder_name: str | None = None


class SeasonUpdate(BaseModel):
    """Schema for updating a season."""

    season_number: int | None = Field(None, ge=0)
    name: str | None = None
    folder_name: str | None = None


class SeasonResponse(BaseModel):
    """Schema for season responses."""

    id: int
    season_number: int
    library_item_id: int
    name: str | None = None
    folder_name: str | None = None
    cover_path: str | None = None
    backdrop_path: str | None = None
    created_at: datetime
    file_count: int = 0

    model_config = {"from_attributes": True}
