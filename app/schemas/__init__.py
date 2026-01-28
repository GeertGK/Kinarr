"""Pydantic schemas for API validation."""

from app.schemas.library_item import (
    LibraryItemCreate,
    LibraryItemUpdate,
    LibraryItemResponse,
    LibraryItemListResponse,
    SeasonCreate,
    SeasonUpdate,
    SeasonResponse,
    SeasonSummary,
)
from app.schemas.media_file import (
    MediaFileResponse,
    MediaFileListResponse,
    AlternativeMatch,
    SuggestedMatch,
    GeminiSuggestion,
    BulkAssignRequest,
    MoveSeasonRequest,
    BulkDecideRequest,
    CreateItemFromFileRequest,
)
from app.schemas.monitored_folder import (
    MonitoredFolderCreate,
    MonitoredFolderUpdate,
    MonitoredFolderResponse,
)
from app.schemas.settings import SettingsResponse, SettingsUpdate
from app.schemas.notification import NotificationResponse

__all__ = [
    # Library items
    "LibraryItemCreate",
    "LibraryItemUpdate",
    "LibraryItemResponse",
    "LibraryItemListResponse",
    "SeasonCreate",
    "SeasonUpdate",
    "SeasonResponse",
    "SeasonSummary",
    # Media files
    "MediaFileResponse",
    "MediaFileListResponse",
    "AlternativeMatch",
    "SuggestedMatch",
    "GeminiSuggestion",
    "BulkAssignRequest",
    "MoveSeasonRequest",
    "BulkDecideRequest",
    "CreateItemFromFileRequest",
    # Monitored folders
    "MonitoredFolderCreate",
    "MonitoredFolderUpdate",
    "MonitoredFolderResponse",
    # Settings
    "SettingsResponse",
    "SettingsUpdate",
    # Notifications
    "NotificationResponse",
]
