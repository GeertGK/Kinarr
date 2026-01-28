"""Application configuration management."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Sortarr"
    debug: bool = False
    log_level: str = "INFO"

    # Paths (defaults for local dev, Docker overrides via env vars)
    data_dir: Path = Path("./data")

    @property
    def database_url(self) -> str:
        """Generate database URL from data_dir."""
        # Resolve to absolute path
        db_path = self.data_dir.resolve() / "sortarr.db"
        return f"sqlite+aiosqlite:///{db_path}"
    default_source_dir: Path = Path("/media/source")
    default_dest_dir: Path = Path("/media/organized")

    # File processing
    file_stability_seconds: int = 1  # Wait for file size to stabilize (seconds)
    supported_extensions: str = ".mp4,.mkv,.avi,.mov,.wmv,.m4v,.webm"

    # Screenshots
    screenshot_count: int = 3
    screenshot_positions: str = "0.25,0.50,0.70"  # Percentage of duration
    screenshot_format: str = "jpg"
    screenshot_quality: int = 85

    # Matching confidence thresholds
    confidence_high: float = 0.90  # Auto-process
    confidence_medium: float = 0.60  # Process + notify
    # Below medium: queue for approval

    # Notifications
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_to: str = ""

    # Webhooks
    webhook_discord: str = ""
    webhook_slack: str = ""
    webhook_generic: str = ""

    # Authentication
    secret_key: str = "change-this-secret-key-in-production"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days
    auth_enabled: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Gemini AI
    gemini_api_key: str = ""
    gemini_enabled: bool = False
    gemini_model: str = "gemini-2.0-flash"
    gemini_context_prompt: str = ""

    @property
    def supported_extensions_list(self) -> list[str]:
        """Return supported extensions as a list."""
        return [ext.strip() for ext in self.supported_extensions.split(",")]

    @property
    def screenshot_positions_list(self) -> list[float]:
        """Return screenshot positions as a list of floats."""
        return [float(pos.strip()) for pos in self.screenshot_positions.split(",")]


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
