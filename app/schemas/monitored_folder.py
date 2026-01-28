"""Monitored folder schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class MonitoredFolderBase(BaseModel):
    """Base monitored folder schema."""

    path: str = Field(..., min_length=1, max_length=1024)
    library_item_id: int | None = None
    enabled: bool = True
    recursive: bool = True
    delete_after_processing: bool = False


class MonitoredFolderCreate(MonitoredFolderBase):
    """Schema for creating a monitored folder."""

    pass


class MonitoredFolderUpdate(BaseModel):
    """Schema for updating a monitored folder."""

    path: str | None = Field(default=None, min_length=1, max_length=1024)
    library_item_id: int | None = None
    enabled: bool | None = None
    recursive: bool | None = None
    delete_after_processing: bool | None = None


class MonitoredFolderResponse(MonitoredFolderBase):
    """Schema for monitored folder responses."""

    id: int
    created_at: datetime
    last_scan_at: datetime | None = None
    library_item_name: str | None = None

    model_config = {"from_attributes": True}
