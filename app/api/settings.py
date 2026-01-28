"""Settings API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings, Settings
from app.database import get_db
from app.models import AppSettings
from app.schemas.settings import SettingsResponse, SettingsUpdate
from app.services.gemini_classifier import GeminiClassifier

router = APIRouter()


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


def _settings_to_response(settings: Settings, db_overrides: dict = None) -> SettingsResponse:
    """Convert Settings object to SettingsResponse with database overrides."""
    db = db_overrides or {}

    return SettingsResponse(
        default_source_dir=db.get("default_source_dir", str(settings.default_source_dir)),
        default_dest_dir=db.get("default_dest_dir", str(settings.default_dest_dir)),
        file_stability_seconds=db.get("file_stability_seconds", settings.file_stability_seconds),
        supported_extensions=db.get("supported_extensions", settings.supported_extensions_list),
        screenshot_count=db.get("screenshot_count", settings.screenshot_count),
        screenshot_positions=db.get("screenshot_positions", settings.screenshot_positions_list),
        screenshot_format=db.get("screenshot_format", settings.screenshot_format),
        screenshot_quality=db.get("screenshot_quality", settings.screenshot_quality),
        confidence_high=db.get("confidence_high", settings.confidence_high),
        confidence_medium=db.get("confidence_medium", settings.confidence_medium),
        smtp_enabled=bool(db.get("smtp_host", settings.smtp_host)),
        smtp_host=db.get("smtp_host", settings.smtp_host),
        smtp_from=db.get("smtp_from", settings.smtp_from),
        smtp_to=db.get("smtp_to", settings.smtp_to),
        webhook_discord_enabled=bool(db.get("webhook_discord", settings.webhook_discord)),
        webhook_slack_enabled=bool(db.get("webhook_slack", settings.webhook_slack)),
        webhook_generic_enabled=bool(db.get("webhook_generic", settings.webhook_generic)),
        auth_enabled=db.get("auth_enabled", settings.auth_enabled),
        gemini_enabled=db.get("gemini_enabled", settings.gemini_enabled),
        gemini_model=db.get("gemini_model", settings.gemini_model),
        gemini_context_prompt=db.get("gemini_context_prompt", settings.gemini_context_prompt),
    )


async def _get_db_settings(db: AsyncSession) -> dict:
    """Get all settings from database and parse them."""
    result = await db.execute(select(AppSettings))
    db_settings = {}
    for setting in result.scalars().all():
        db_settings[setting.key] = _parse_db_value(setting.value, setting.value_type or "str")
    return db_settings


@router.get("", response_model=SettingsResponse)
async def get_app_settings(
    db: AsyncSession = Depends(get_db),
):
    """Get current application settings."""
    settings = get_settings()

    # Get database overrides
    db_overrides = await _get_db_settings(db)

    # Create response from config with DB overrides
    return _settings_to_response(settings, db_overrides)


@router.put("", response_model=SettingsResponse)
async def update_app_settings(
    data: SettingsUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update application settings.

    Note: Some settings require application restart to take effect.
    Settings are stored in the database and override environment variables.
    """
    settings = get_settings()
    update_data = data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        if value is not None:
            # Check if setting already exists
            result = await db.execute(
                select(AppSettings).where(AppSettings.key == key)
            )
            existing = result.scalar_one_or_none()

            if existing:
                # Handle list values
                if isinstance(value, list):
                    existing.value = ",".join(str(v) for v in value)
                    existing.value_type = "list"
                elif isinstance(value, bool):
                    existing.value = str(value).lower()
                    existing.value_type = "bool"
                elif isinstance(value, int):
                    existing.value = str(value)
                    existing.value_type = "int"
                elif isinstance(value, float):
                    existing.value = str(value)
                    existing.value_type = "float"
                else:
                    existing.value = str(value)
                    existing.value_type = "str"
            else:
                # Create new setting
                if isinstance(value, list):
                    db_value = ",".join(str(v) for v in value)
                    value_type = "list"
                elif isinstance(value, bool):
                    db_value = str(value).lower()
                    value_type = "bool"
                elif isinstance(value, int):
                    db_value = str(value)
                    value_type = "int"
                elif isinstance(value, float):
                    db_value = str(value)
                    value_type = "float"
                else:
                    db_value = str(value)
                    value_type = "str"

                new_setting = AppSettings(
                    key=key,
                    value=db_value,
                    value_type=value_type,
                )
                db.add(new_setting)

    await db.commit()

    # Return updated settings with database overrides
    db_overrides = await _get_db_settings(db)
    return _settings_to_response(settings, db_overrides)


@router.get("/paths")
async def get_paths():
    """Get configured paths for file browser."""
    settings = get_settings()
    return {
        "source_dir": str(settings.default_source_dir),
        "dest_dir": str(settings.default_dest_dir),
        "data_dir": str(settings.data_dir),
    }


@router.post("/test-gemini")
async def test_gemini_connection(
    db: AsyncSession = Depends(get_db),
):
    """Test if Gemini API key is valid."""
    # Get API key from database (since env settings are cached)
    result = await db.execute(
        select(AppSettings).where(AppSettings.key == "gemini_api_key")
    )
    db_setting = result.scalar_one_or_none()

    api_key = db_setting.value if db_setting else get_settings().gemini_api_key

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gemini API key not configured",
        )

    # Create classifier with the API key from database
    gemini = GeminiClassifier(api_key_override=api_key)
    success = await gemini.test_connection()

    if success:
        return {"success": True, "message": "Connection successful"}
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connection failed - please check your API key",
        )


@router.get("/gemini-models")
async def list_gemini_models(
    db: AsyncSession = Depends(get_db),
):
    """List available Gemini models for the configured API key."""
    # Get API key from database
    result = await db.execute(
        select(AppSettings).where(AppSettings.key == "gemini_api_key")
    )
    db_setting = result.scalar_one_or_none()

    api_key = db_setting.value if db_setting else get_settings().gemini_api_key

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gemini API key not configured",
        )

    models = await GeminiClassifier.list_available_models(api_key)
    return {"models": models}


@router.get("/ai-stats")
async def get_ai_stats(
    days: int = 30,
):
    """Get AI usage statistics."""
    stats = await GeminiClassifier.get_usage_stats(days=days)
    return stats


@router.get("/gemini-status")
async def get_gemini_status(
    db: AsyncSession = Depends(get_db),
):
    """Get current Gemini connection status and configuration."""
    settings = get_settings()

    # Get all database settings
    db_overrides = await _get_db_settings(db)

    api_key = db_overrides.get("gemini_api_key") or settings.gemini_api_key
    has_api_key = bool(api_key)

    # Test connection if we have an API key
    connected = False
    if has_api_key:
        gemini = GeminiClassifier(api_key_override=api_key)
        connected = await gemini.test_connection()

    # Use database values if available, otherwise fall back to config
    gemini_enabled = db_overrides.get("gemini_enabled", settings.gemini_enabled)
    gemini_model = db_overrides.get("gemini_model", settings.gemini_model)
    gemini_context_prompt = db_overrides.get("gemini_context_prompt", settings.gemini_context_prompt)

    return {
        "has_api_key": has_api_key,
        "connected": connected,
        "enabled": gemini_enabled,
        "model": gemini_model,
        "has_context_prompt": bool(gemini_context_prompt),
    }
