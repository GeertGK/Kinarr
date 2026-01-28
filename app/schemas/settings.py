"""Settings schemas."""

from pydantic import BaseModel, Field


class SettingsResponse(BaseModel):
    """Schema for application settings response."""

    # Paths
    default_source_dir: str
    default_dest_dir: str

    # File processing
    file_stability_seconds: int
    supported_extensions: list[str]

    # Screenshots
    screenshot_count: int
    screenshot_positions: list[float]
    screenshot_format: str
    screenshot_quality: int

    # Matching
    confidence_high: float
    confidence_medium: float

    # Notifications
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_from: str = ""
    smtp_to: str = ""

    webhook_discord_enabled: bool = False
    webhook_slack_enabled: bool = False
    webhook_generic_enabled: bool = False

    # Auth
    auth_enabled: bool = False

    # Gemini AI
    gemini_enabled: bool = False
    gemini_model: str = "gemini-2.0-flash"
    gemini_context_prompt: str = ""
    # Note: API key not returned for security


class SettingsUpdate(BaseModel):
    """Schema for updating application settings."""

    # Paths
    default_source_dir: str | None = None
    default_dest_dir: str | None = None

    # File processing
    file_stability_seconds: int | None = Field(default=None, ge=1, le=60)
    supported_extensions: list[str] | None = None

    # Screenshots
    screenshot_count: int | None = Field(default=None, ge=1, le=10)
    screenshot_positions: list[float] | None = None
    screenshot_format: str | None = None
    screenshot_quality: int | None = Field(default=None, ge=1, le=100)

    # Matching
    confidence_high: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence_medium: float | None = Field(default=None, ge=0.0, le=1.0)

    # Notifications
    smtp_host: str | None = None
    smtp_port: int | None = None
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    smtp_to: str | None = None

    webhook_discord: str | None = None
    webhook_slack: str | None = None
    webhook_generic: str | None = None

    # Gemini AI
    gemini_api_key: str | None = None
    gemini_enabled: bool | None = None
    gemini_model: str | None = None
    gemini_context_prompt: str | None = None
