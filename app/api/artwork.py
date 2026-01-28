"""Artwork management API endpoints."""

import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import LibraryItem, Season
from app.config import get_settings

router = APIRouter()
settings = get_settings()

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
ARTWORK_TYPES = {"cover", "backdrop"}


def get_library_item_folder(item: LibraryItem) -> Path:
    """Get the filesystem path for a library item folder."""
    base_dir = settings.default_dest_dir
    if item.item_type == "movie":
        return Path(base_dir) / "Movies" / item.effective_folder_name
    else:
        return Path(base_dir) / "Shows" / item.effective_folder_name


def get_season_folder(item: LibraryItem, season: Season) -> Path:
    """Get the filesystem path for a season folder."""
    return get_library_item_folder(item) / season.effective_folder_name


@router.post("/library/{item_id}/{artwork_type}")
async def upload_library_item_artwork(
    item_id: int,
    artwork_type: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload cover or backdrop image for a library item.

    - cover.jpg: Main poster image
    - backdrop.jpg: Background/fanart image
    """
    if artwork_type not in ARTWORK_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid artwork type. Must be one of: {ARTWORK_TYPES}",
        )

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {ALLOWED_IMAGE_TYPES}",
        )

    # Get library item
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    # Determine file extension and output path
    ext = _get_extension(file.content_type)
    item_folder = get_library_item_folder(item)
    item_folder.mkdir(parents=True, exist_ok=True)

    # Jellyfin naming: poster.jpg, backdrop.jpg
    filename = "poster" if artwork_type == "cover" else "backdrop"
    output_path = item_folder / f"{filename}.{ext}"

    # Save file
    try:
        with open(output_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
    finally:
        file.file.close()

    # Update database
    if artwork_type == "cover":
        item.cover_path = str(output_path)
    else:
        item.backdrop_path = str(output_path)

    await db.commit()

    return {
        "message": f"Uploaded {artwork_type} for library item",
        "path": str(output_path),
    }


@router.post("/seasons/{season_id}/{artwork_type}")
async def upload_season_artwork(
    season_id: int,
    artwork_type: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload cover or backdrop image for a season.

    - cover.jpg: Season poster image
    - backdrop.jpg: Season background image
    """
    if artwork_type not in ARTWORK_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid artwork type. Must be one of: {ARTWORK_TYPES}",
        )

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {ALLOWED_IMAGE_TYPES}",
        )

    # Get season with library item
    result = await db.execute(
        select(Season).where(Season.id == season_id)
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    # Get library item
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == season.library_item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    # Determine file extension and output path
    ext = _get_extension(file.content_type)
    season_folder = get_season_folder(item, season)
    season_folder.mkdir(parents=True, exist_ok=True)

    # Jellyfin naming: poster.jpg, backdrop.jpg (or seasonXX-poster.jpg at show level)
    filename = "poster" if artwork_type == "cover" else "backdrop"
    output_path = season_folder / f"{filename}.{ext}"

    # Save file
    try:
        with open(output_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
    finally:
        file.file.close()

    # Update database
    if artwork_type == "cover":
        season.cover_path = str(output_path)
    else:
        season.backdrop_path = str(output_path)

    await db.commit()

    return {
        "message": f"Uploaded {artwork_type} for season",
        "path": str(output_path),
    }


@router.delete("/library/{item_id}/{artwork_type}")
async def delete_library_item_artwork(
    item_id: int,
    artwork_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete artwork from a library item."""
    if artwork_type not in ARTWORK_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid artwork type. Must be one of: {ARTWORK_TYPES}",
        )

    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    # Get path and delete file
    path = item.cover_path if artwork_type == "cover" else item.backdrop_path
    if path:
        try:
            Path(path).unlink(missing_ok=True)
        except Exception:
            pass

        if artwork_type == "cover":
            item.cover_path = None
        else:
            item.backdrop_path = None

        await db.commit()

    return {"message": f"Deleted {artwork_type} from library item"}


@router.delete("/seasons/{season_id}/{artwork_type}")
async def delete_season_artwork(
    season_id: int,
    artwork_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete artwork from a season."""
    if artwork_type not in ARTWORK_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid artwork type. Must be one of: {ARTWORK_TYPES}",
        )

    result = await db.execute(
        select(Season).where(Season.id == season_id)
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    # Get path and delete file
    path = season.cover_path if artwork_type == "cover" else season.backdrop_path
    if path:
        try:
            Path(path).unlink(missing_ok=True)
        except Exception:
            pass

        if artwork_type == "cover":
            season.cover_path = None
        else:
            season.backdrop_path = None

        await db.commit()

    return {"message": f"Deleted {artwork_type} from season"}


def _get_extension(content_type: str) -> str:
    """Get file extension from content type."""
    mapping = {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
    }
    return mapping.get(content_type, "jpg")
