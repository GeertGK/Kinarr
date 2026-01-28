"""Notification schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    """Schema for notification responses."""

    id: int
    level: Literal["info", "success", "warning", "error"]
    category: str
    title: str
    message: str
    entity_type: str | None = None
    entity_id: int | None = None
    read: bool
    read_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    """Schema for notification list responses."""

    items: list[NotificationResponse]
    total: int
    unread_count: int
