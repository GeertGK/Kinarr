"""Settings service for accessing application settings."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import async_session_maker
from app.models import AppSettings


def _parse_db_value(value: str, value_type: str):
    """Parse database value back to its original type."""
    if value_type == "bool":
        return value.lower() in ("true", "1", "yes")
    elif value_type == "int":
        return int(value)
    elif value_type == "float":
        return float(value)
    elif value_type == "list":
        return [v.strip() for v in value.split(",") if v.strip()]
    return value


async def get_setting(key: str, default=None):
    """Get a single setting value, checking database first then config.

    Args:
        key: The setting key to retrieve
        default: Default value if setting not found

    Returns:
        The setting value from database if overridden, otherwise from config
    """
    # Try to get from database first
    async with async_session_maker() as db:
        result = await db.execute(
            select(AppSettings).where(AppSettings.key == key)
        )
        db_setting = result.scalar_one_or_none()

        if db_setting:
            return _parse_db_value(db_setting.value, db_setting.value_type or "str")

    # Fall back to config
    settings = get_settings()
    config_value = getattr(settings, key, None)

    if config_value is not None:
        return str(config_value) if hasattr(config_value, '__fspath__') else config_value

    return default


async def set_setting(key: str, value, value_type: str = "str") -> None:
    """Set a setting value in the database.

    Args:
        key: The setting key
        value: The value to set
        value_type: The type of the value (str, bool, int, float, list)
    """
    async with async_session_maker() as db:
        result = await db.execute(
            select(AppSettings).where(AppSettings.key == key)
        )
        existing = result.scalar_one_or_none()

        # Convert value to string for storage
        if isinstance(value, bool):
            str_value = str(value).lower()
            value_type = "bool"
        elif isinstance(value, int):
            str_value = str(value)
            value_type = "int"
        elif isinstance(value, float):
            str_value = str(value)
            value_type = "float"
        elif isinstance(value, list):
            str_value = ",".join(str(v) for v in value)
            value_type = "list"
        else:
            str_value = str(value)

        if existing:
            existing.value = str_value
            existing.value_type = value_type
        else:
            new_setting = AppSettings(
                key=key,
                value=str_value,
                value_type=value_type,
            )
            db.add(new_setting)

        await db.commit()


async def get_all_settings() -> dict:
    """Get all settings merged from config and database.

    Database values take precedence over config values.

    Returns:
        Dictionary of all settings
    """
    settings = get_settings()
    result = {}

    # Start with config values
    for key in [
        "default_source_dir",
        "default_dest_dir",
        "file_stability_seconds",
        "supported_extensions",
        "screenshot_count",
        "screenshot_positions",
        "screenshot_format",
        "screenshot_quality",
        "confidence_high",
        "confidence_medium",
        "smtp_host",
        "smtp_port",
        "smtp_user",
        "smtp_from",
        "smtp_to",
        "webhook_discord",
        "webhook_slack",
        "webhook_generic",
        "auth_enabled",
        "gemini_enabled",
        "gemini_model",
        "gemini_context_prompt",
    ]:
        config_value = getattr(settings, key, None)
        if config_value is not None:
            if hasattr(config_value, '__fspath__'):
                result[key] = str(config_value)
            elif key == "supported_extensions":
                result[key] = settings.supported_extensions_list
            elif key == "screenshot_positions":
                result[key] = settings.screenshot_positions_list
            else:
                result[key] = config_value

    # Override with database values
    async with async_session_maker() as db:
        db_result = await db.execute(select(AppSettings))
        for setting in db_result.scalars().all():
            result[setting.key] = _parse_db_value(setting.value, setting.value_type or "str")

    return result
