"""Library API endpoints."""

import io
import json
import re
import shutil
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Response
from fastapi.responses import FileResponse
from PIL import Image
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import LibraryItem, Season, MediaFile, MonitoredFolder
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
from app.schemas.media_file import MediaFileResponse, MediaFileListResponse
from app.config import get_settings
from app.services.metadata_images import MetadataImageGenerator
from app.services.nfo_generator import NFOGenerator

router = APIRouter()
settings = get_settings()
metadata_gen = MetadataImageGenerator()


def sanitize_folder_name(name: str) -> str:
    """Sanitize a name for use as a folder name."""
    # Remove or replace invalid characters
    invalid_chars = '<>:"/\\|?*'
    result = name
    for char in invalid_chars:
        result = result.replace(char, "")
    # Replace multiple spaces with single space
    result = re.sub(r"\s+", " ", result)
    # Remove leading/trailing whitespace and dots
    result = result.strip(". ")
    return result


def get_destination_path(name: str, item_type: str, year: int | None = None) -> str:
    """Generate the destination path for a library item.

    Movies: /media/organized/Movies/Movie Name (Year)/
    TV Shows: /media/organized/Shows/Show Name (Year)/
    """
    folder_name = sanitize_folder_name(name)
    if year:
        folder_name = f"{folder_name} ({year})"

    type_folder = "Movies" if item_type == "movie" else "Shows"
    return str(Path(settings.default_dest_dir) / type_folder / folder_name)


def ensure_folder_exists(path: str) -> None:
    """Create the folder if it doesn't exist."""
    Path(path).mkdir(parents=True, exist_ok=True)


def build_library_item_response(item: LibraryItem, file_count: int = 0, pending_count: int = 0) -> LibraryItemResponse:
    """Build a LibraryItemResponse from a LibraryItem model."""
    # Parse regex patterns from JSON
    regex_patterns = []
    if item.regex_patterns:
        try:
            regex_patterns = json.loads(item.regex_patterns)
        except json.JSONDecodeError:
            pass

    # Build season summaries
    seasons = []
    if item.item_type == "tv_show":
        for season in item.seasons:
            season_file_count = sum(1 for f in item.files if f.season_id == season.id and f.status == "processed")
            seasons.append(SeasonSummary(
                id=season.id,
                season_number=season.season_number,
                name=season.name,
                folder_name=season.folder_name,
                file_count=season_file_count,
            ))
        seasons.sort(key=lambda s: s.season_number)

    return LibraryItemResponse(
        id=item.id,
        name=item.name,
        item_type=item.item_type,
        regex_patterns=regex_patterns,
        destination_path=item.destination_path,
        year=item.year,
        description=item.description,
        folder_name=item.folder_name,
        cover_path=item.cover_path,
        backdrop_path=item.backdrop_path,
        auto_process=item.auto_process,
        confidence_threshold=item.confidence_threshold,
        generate_screenshots=item.generate_screenshots,
        generate_nfo=item.generate_nfo,
        created_at=item.created_at,
        updated_at=item.updated_at,
        file_count=file_count,
        pending_count=pending_count,
        seasons=seasons,
    )


# Library Item CRUD

@router.get("", response_model=LibraryItemListResponse)
async def list_library_items(
    item_type: Literal["movie", "tv_show"] | None = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """List all library items, optionally filtered by type."""
    query = (
        select(LibraryItem)
        .options(selectinload(LibraryItem.seasons))
        .options(selectinload(LibraryItem.files))
    )

    if item_type:
        query = query.where(LibraryItem.item_type == item_type)

    query = query.order_by(LibraryItem.name).offset(skip).limit(limit)
    result = await db.execute(query)
    items = result.scalars().all()

    # Get total count
    count_query = select(func.count(LibraryItem.id))
    if item_type:
        count_query = count_query.where(LibraryItem.item_type == item_type)
    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    response_items = []
    for item in items:
        processed_count = sum(1 for f in item.files if f.status == "processed")
        pending_count = sum(1 for f in item.files if f.status == "pending")
        response_items.append(build_library_item_response(item, processed_count, pending_count))

    return LibraryItemListResponse(items=response_items, total=total)


@router.post("", response_model=LibraryItemResponse, status_code=status.HTTP_201_CREATED)
async def create_library_item(
    data: LibraryItemCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new library item (movie or TV show)."""
    # Check if name already exists
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.name == data.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Library item with this name already exists",
        )

    # Validate regex patterns
    for pattern in data.regex_patterns:
        try:
            re.compile(pattern)
        except re.error as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid regex pattern '{pattern}': {e}",
            )

    # Auto-generate destination path
    destination_path = get_destination_path(data.name, data.item_type, data.year)
    ensure_folder_exists(destination_path)

    # Serialize regex patterns to JSON
    regex_patterns_json = json.dumps(data.regex_patterns) if data.regex_patterns else None

    item = LibraryItem(
        name=data.name,
        item_type=data.item_type,
        regex_patterns=regex_patterns_json,
        destination_path=destination_path,
        year=data.year,
        description=data.description,
        folder_name=data.folder_name,
        auto_process=data.auto_process,
        confidence_threshold=data.confidence_threshold,
        generate_screenshots=data.generate_screenshots,
        generate_nfo=data.generate_nfo,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    # Generate metadata images for the new library item
    # Note: destination_path already includes the item folder name
    item_folder = Path(destination_path)
    if data.item_type == "movie":
        images = await metadata_gen.generate_movie_images(
            movie_path=item_folder,
            movie_name=data.name,
            year=data.year,
        )
        if "cover" in images:
            item.cover_path = str(images["cover"])
        if "backdrop" in images:
            item.backdrop_path = str(images["backdrop"])
    else:
        images = await metadata_gen.generate_show_images(
            show_path=item_folder,
            show_name=data.name,
            year=data.year,
        )
        if "cover" in images:
            item.cover_path = str(images["cover"])
    await db.commit()

    return build_library_item_response(item)


@router.get("/{item_id}", response_model=LibraryItemResponse)
async def get_library_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a library item by ID."""
    result = await db.execute(
        select(LibraryItem)
        .options(selectinload(LibraryItem.seasons))
        .options(selectinload(LibraryItem.files))
        .where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    processed_count = sum(1 for f in item.files if f.status == "processed")
    pending_count = sum(1 for f in item.files if f.status == "pending")
    return build_library_item_response(item, processed_count, pending_count)


@router.put("/{item_id}", response_model=LibraryItemResponse)
async def update_library_item(
    item_id: int,
    data: LibraryItemUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a library item."""
    result = await db.execute(
        select(LibraryItem)
        .options(selectinload(LibraryItem.seasons))
        .options(selectinload(LibraryItem.files))
        .where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    # Check name uniqueness if being changed
    if data.name and data.name != item.name:
        existing = await db.execute(
            select(LibraryItem).where(LibraryItem.name == data.name)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Library item with this name already exists",
            )

        # Update destination path when name changes
        new_destination = get_destination_path(data.name, item.item_type, data.year or item.year)
        ensure_folder_exists(new_destination)
        item.destination_path = new_destination

    # Validate and serialize regex patterns if provided
    if data.regex_patterns is not None:
        for pattern in data.regex_patterns:
            try:
                re.compile(pattern)
            except re.error as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid regex pattern '{pattern}': {e}",
                )
        item.regex_patterns = json.dumps(data.regex_patterns)

    # Update other fields
    update_data = data.model_dump(exclude_unset=True, exclude={"regex_patterns"})
    for field, value in update_data.items():
        setattr(item, field, value)

    await db.commit()
    await db.refresh(item)

    processed_count = sum(1 for f in item.files if f.status == "processed")
    pending_count = sum(1 for f in item.files if f.status == "pending")
    return build_library_item_response(item, processed_count, pending_count)


@router.delete("/{item_id}")
async def delete_library_item(
    item_id: int,
    delete_files: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """Delete a library item (cascades to seasons and files).

    Args:
        item_id: The library item ID to delete
        delete_files: If True, also delete the physical files and folders
    """
    import shutil

    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    destination_path = item.destination_path
    item_name = item.name

    await db.delete(item)
    await db.commit()

    # Delete physical files if requested
    files_deleted = False
    if delete_files and destination_path:
        dest_path = Path(destination_path)
        if dest_path.exists():
            try:
                shutil.rmtree(dest_path)
                files_deleted = True
            except Exception as e:
                # Log but don't fail - DB deletion already succeeded
                import logging
                logging.warning(f"Failed to delete files at {dest_path}: {e}")

    return {
        "message": f"Deleted {item_name}",
        "files_deleted": files_deleted,
    }


@router.post("/bulk-delete")
async def bulk_delete_library_items(
    item_ids: list[int],
    delete_files: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """Delete multiple library items at once.

    Args:
        item_ids: List of library item IDs to delete
        delete_files: If True, also delete the physical files and folders
    """
    import shutil

    if not item_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No item IDs provided",
        )

    # Get all items
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id.in_(item_ids))
    )
    items = list(result.scalars().all())

    if not items:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No library items found",
        )

    deleted_count = 0
    files_deleted_count = 0
    errors = []

    for item in items:
        destination_path = item.destination_path
        item_name = item.name

        try:
            await db.delete(item)
            deleted_count += 1

            # Delete physical files if requested
            if delete_files and destination_path:
                dest_path = Path(destination_path)
                if dest_path.exists():
                    try:
                        shutil.rmtree(dest_path)
                        files_deleted_count += 1
                    except Exception as e:
                        errors.append({"item": item_name, "error": f"Failed to delete files: {e}"})
        except Exception as e:
            errors.append({"item": item_name, "error": str(e)})

    await db.commit()

    return {
        "message": f"Deleted {deleted_count} items",
        "deleted_count": deleted_count,
        "files_deleted_count": files_deleted_count,
        "errors": errors,
    }


# Files for Library Item

@router.get("/{item_id}/files", response_model=MediaFileListResponse)
async def list_library_item_files(
    item_id: int,
    status_filter: str | None = None,
    season_id: int | None = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List files for a library item."""
    # Verify item exists
    item_result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    if not item_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    query = (
        select(MediaFile)
        .options(selectinload(MediaFile.library_item))
        .options(selectinload(MediaFile.season))
        .where(MediaFile.library_item_id == item_id)
    )

    if status_filter:
        query = query.where(MediaFile.status == status_filter)
    if season_id:
        query = query.where(MediaFile.season_id == season_id)

    query = query.order_by(MediaFile.episode_number, MediaFile.part_number, MediaFile.created_at)

    # Get total count
    count_query = select(func.count(MediaFile.id)).where(MediaFile.library_item_id == item_id)
    if status_filter:
        count_query = count_query.where(MediaFile.status == status_filter)
    if season_id:
        count_query = count_query.where(MediaFile.season_id == season_id)
    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    result = await db.execute(query.offset(skip).limit(limit))
    files = result.scalars().all()

    items = []
    for f in files:
        screenshot_paths = []
        if f.screenshot_paths:
            try:
                screenshot_paths = json.loads(f.screenshot_paths)
            except json.JSONDecodeError:
                pass

        items.append(MediaFileResponse(
            id=f.id,
            library_item_id=f.library_item_id,
            library_item_name=f.library_item.name if f.library_item else None,
            season_id=f.season_id,
            season_number=f.season.season_number if f.season else None,
            source_path=f.source_path,
            original_filename=f.original_filename,
            destination_path=f.destination_path,
            new_filename=f.new_filename,
            episode_number=f.episode_number,
            part_number=f.part_number,
            title=f.title,
            year=f.year,
            file_size=f.file_size,
            file_extension=f.file_extension,
            duration_seconds=f.duration_seconds,
            screenshot_paths=screenshot_paths,
            nfo_path=f.nfo_path,
            status=f.status,
            confidence=f.confidence,
            matched_by=f.matched_by,
            match_reason=f.match_reason,
            created_at=f.created_at,
            processed_at=f.processed_at,
        ))

    return MediaFileListResponse(items=items, total=total)


# Seasons (TV Shows only)

@router.get("/{item_id}/seasons", response_model=list[SeasonResponse])
async def list_seasons(
    item_id: int,
    db: AsyncSession = Depends(get_db),
):
    """List all seasons for a TV show library item."""
    # Verify item exists and is a TV show
    item_result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = item_result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    if item.item_type != "tv_show":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seasons are only available for TV shows",
        )

    result = await db.execute(
        select(Season)
        .options(selectinload(Season.files))
        .where(Season.library_item_id == item_id)
        .order_by(Season.season_number)
    )
    seasons = result.scalars().all()

    return [
        SeasonResponse(
            id=season.id,
            season_number=season.season_number,
            library_item_id=season.library_item_id,
            name=season.name,
            folder_name=season.folder_name,
            cover_path=season.cover_path,
            backdrop_path=season.backdrop_path,
            created_at=season.created_at,
            file_count=sum(1 for f in season.files if f.status == "processed"),
        )
        for season in seasons
    ]


@router.post("/{item_id}/seasons", response_model=SeasonResponse, status_code=status.HTTP_201_CREATED)
async def create_season(
    item_id: int,
    data: SeasonCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new season for a TV show library item."""
    # Verify item exists and is a TV show
    item_result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = item_result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    if item.item_type != "tv_show":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seasons can only be created for TV shows",
        )

    # Check for duplicate season number
    existing = await db.execute(
        select(Season).where(
            Season.library_item_id == item_id,
            Season.season_number == data.season_number,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Season with this number already exists",
        )

    # Create season folder
    # Note: item.destination_path already includes the show folder name
    season_folder = data.folder_name or f"Season {data.season_number:02d}"
    season_path = Path(item.destination_path) / season_folder
    ensure_folder_exists(str(season_path))

    season = Season(
        library_item_id=item_id,
        season_number=data.season_number,
        name=data.name,
        folder_name=data.folder_name,
    )
    db.add(season)
    await db.flush()

    # Generate metadata images for the season
    images = await metadata_gen.generate_season_images(
        season_path=season_path,
        show_name=item.name,
        season_number=data.season_number,
        season_name=data.name,
    )
    if "cover" in images:
        season.cover_path = str(images["cover"])
    if "backdrop" in images:
        season.backdrop_path = str(images["backdrop"])

    await db.commit()
    await db.refresh(season)

    return SeasonResponse(
        id=season.id,
        season_number=season.season_number,
        library_item_id=season.library_item_id,
        name=season.name,
        folder_name=season.folder_name,
        cover_path=season.cover_path,
        backdrop_path=season.backdrop_path,
        created_at=season.created_at,
        file_count=0,
    )


@router.put("/{item_id}/seasons/{season_number}", response_model=SeasonResponse)
async def update_season(
    item_id: int,
    season_number: int,
    data: SeasonUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a season."""
    result = await db.execute(
        select(Season)
        .options(selectinload(Season.files))
        .where(
            Season.library_item_id == item_id,
            Season.season_number == season_number,
        )
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    # Check if new season number already exists (when changing season number)
    if data.season_number is not None and data.season_number != season_number:
        existing = await db.execute(
            select(Season).where(
                Season.library_item_id == item_id,
                Season.season_number == data.season_number,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Season {data.season_number} already exists",
            )

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(season, field, value)

    await db.commit()
    await db.refresh(season)

    return SeasonResponse(
        id=season.id,
        season_number=season.season_number,
        library_item_id=season.library_item_id,
        name=season.name,
        folder_name=season.folder_name,
        cover_path=season.cover_path,
        backdrop_path=season.backdrop_path,
        created_at=season.created_at,
        file_count=sum(1 for f in season.files if f.status == "processed"),
    )


@router.delete("/{item_id}/seasons/{season_number}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_season(
    item_id: int,
    season_number: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a season."""
    result = await db.execute(
        select(Season).where(
            Season.library_item_id == item_id,
            Season.season_number == season_number,
        )
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    await db.delete(season)
    await db.commit()


# Scan and Process

@router.post("/{item_id}/scan")
async def scan_for_matching_files(
    item_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Scan monitored folders for files matching this library item's regex patterns."""
    result = await db.execute(
        select(LibraryItem)
        .options(selectinload(LibraryItem.monitored_folders))
        .where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    # Get regex patterns
    patterns = []
    if item.regex_patterns:
        try:
            patterns = json.loads(item.regex_patterns)
        except json.JSONDecodeError:
            pass

    if not patterns:
        return {"message": "No regex patterns configured", "matched_files": 0}

    # Compile patterns
    compiled_patterns = []
    for pattern in patterns:
        try:
            compiled_patterns.append(re.compile(pattern, re.IGNORECASE))
        except re.error:
            pass

    if not compiled_patterns:
        return {"message": "No valid regex patterns", "matched_files": 0}

    # Get all monitored folders (not just for this item)
    folders_result = await db.execute(
        select(MonitoredFolder).where(MonitoredFolder.enabled == True)
    )
    folders = folders_result.scalars().all()

    matched_count = 0
    for folder in folders:
        folder_path = Path(folder.path)
        if not folder_path.exists():
            continue

        # Scan for files
        if folder.recursive:
            files = list(folder_path.rglob("*"))
        else:
            files = list(folder_path.glob("*"))

        for file_path in files:
            if not file_path.is_file():
                continue

            # Check extension
            if file_path.suffix.lower() not in settings.supported_extensions_list:
                continue

            # Check if already tracked
            existing = await db.execute(
                select(MediaFile).where(MediaFile.source_path == str(file_path))
            )
            if existing.scalar_one_or_none():
                continue

            # Check against patterns
            filename = file_path.name
            for compiled in compiled_patterns:
                if compiled.search(filename):
                    # Create media file record
                    media_file = MediaFile(
                        library_item_id=item.id,
                        source_path=str(file_path),
                        original_filename=filename,
                        file_size=file_path.stat().st_size,
                        file_extension=file_path.suffix.lower(),
                        status="matched",
                        confidence=0.95,
                        matched_by="regex",
                        match_reason=f"Matched pattern: {compiled.pattern}",
                    )
                    db.add(media_file)
                    matched_count += 1
                    break

    await db.commit()
    return {"message": f"Scan complete", "matched_files": matched_count}


@router.post("/{item_id}/process")
async def process_matched_files(
    item_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Process all matched files for this library item."""
    from app.services.file_processor import FileProcessor

    result = await db.execute(
        select(LibraryItem)
        .options(selectinload(LibraryItem.seasons))
        .where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    # Get matched files
    files_result = await db.execute(
        select(MediaFile)
        .where(
            MediaFile.library_item_id == item_id,
            MediaFile.status == "matched",
        )
        .order_by(MediaFile.original_filename)
    )
    files = files_result.scalars().all()

    if not files:
        return {"message": "No matched files to process", "processed": 0}

    processor = FileProcessor(db)
    processed_count = 0
    errors = []

    for media_file in files:
        try:
            await processor.process_media_file(media_file, item)
            processed_count += 1
        except Exception as e:
            errors.append({"file": media_file.original_filename, "error": str(e)})

    return {
        "message": "Processing complete",
        "processed": processed_count,
        "errors": errors,
    }


# ============================================================================
# Image Upload/Download/Delete Endpoints
# ============================================================================

ALLOWED_IMAGE_TYPES = {"cover", "backdrop", "logo", "thumbnail", "banner"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGE_FILENAMES = {
    "cover": "cover.jpg",
    "backdrop": "backdrop.webp",
    "logo": "logo.png",
    "thumbnail": "thumbnail.jpg",
    "banner": "banner.jpg",
}

# Jellyfin recommended image dimensions
IMAGE_DIMENSIONS = {
    "cover": (1000, 1500),      # 2:3 ratio (poster)
    "backdrop": (1920, 1080),   # 16:9 ratio (fanart)
    "logo": (800, 310),         # Logo with transparency
    "thumbnail": (320, 180),    # Small preview
    "banner": (1000, 185),      # Wide banner
}


def resize_image_for_jellyfin(image_data: bytes, image_type: str, output_format: str = "JPEG") -> bytes:
    """Resize an image to Jellyfin recommended dimensions while maintaining aspect ratio.

    Args:
        image_data: Raw image bytes
        image_type: Type of image (cover, backdrop, etc.)
        output_format: Output format (JPEG, PNG, WEBP)

    Returns:
        Resized image bytes
    """
    target_size = IMAGE_DIMENSIONS.get(image_type)
    if not target_size:
        return image_data

    target_width, target_height = target_size

    # Open image
    img = Image.open(io.BytesIO(image_data))

    # Convert to RGB if necessary (for JPEG output)
    if output_format.upper() == "JPEG" and img.mode in ("RGBA", "P"):
        # Create white background for transparent images
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
        img = background
    elif output_format.upper() != "PNG" and img.mode == "RGBA":
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        img = background

    # Calculate aspect ratios
    original_ratio = img.width / img.height
    target_ratio = target_width / target_height

    # Resize to fit within target dimensions, maintaining aspect ratio
    if original_ratio > target_ratio:
        # Image is wider than target, fit to width
        new_width = target_width
        new_height = int(target_width / original_ratio)
    else:
        # Image is taller than target, fit to height
        new_height = target_height
        new_width = int(target_height * original_ratio)

    # For covers and backdrops, we want to fill the entire space
    # So we crop to the target aspect ratio first, then resize
    if image_type in ("cover", "backdrop"):
        if original_ratio > target_ratio:
            # Crop width
            new_crop_width = int(img.height * target_ratio)
            left = (img.width - new_crop_width) // 2
            img = img.crop((left, 0, left + new_crop_width, img.height))
        else:
            # Crop height
            new_crop_height = int(img.width / target_ratio)
            top = (img.height - new_crop_height) // 2
            img = img.crop((0, top, img.width, top + new_crop_height))

        # Now resize to exact target dimensions
        img = img.resize((target_width, target_height), Image.Resampling.LANCZOS)
    else:
        # For other types, just resize maintaining aspect ratio
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    # Save to bytes
    output = io.BytesIO()
    save_kwargs = {"quality": 90}
    if output_format.upper() == "WEBP":
        save_kwargs["quality"] = 85
    elif output_format.upper() == "PNG":
        save_kwargs = {"optimize": True}

    img.save(output, format=output_format.upper(), **save_kwargs)
    return output.getvalue()


def get_image_path(item: LibraryItem, image_type: str, season: Season | None = None) -> Path:
    """Get the image path for an item/season, searching all supported extensions.

    Searches for the image file with any supported extension.
    Returns the path to the found file, or a default path if not found.
    """
    base_path = Path(item.destination_path)

    if season:
        base_path = base_path / season.effective_folder_name

    # Get the base filename without extension
    base_filename = Path(IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")).stem

    # Search for the file with any allowed extension
    for ext in ALLOWED_IMAGE_EXTENSIONS:
        image_path = base_path / f"{base_filename}{ext}"
        if image_path.exists():
            return image_path

    # Return default path even if it doesn't exist (for error handling)
    return base_path / IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")


@router.get("/{item_id}/images/{image_type}")
async def get_library_image(
    item_id: int,
    image_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Get an image for a library item."""
    if image_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {', '.join(ALLOWED_IMAGE_TYPES)}",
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

    image_path = get_image_path(item, image_type)

    if not image_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found",
        )

    return FileResponse(
        path=str(image_path),
        media_type=f"image/{image_path.suffix.lstrip('.')}",
    )


@router.post("/{item_id}/images/{image_type}")
async def upload_library_image(
    item_id: int,
    image_type: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload or replace an image for a library item."""
    if image_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {', '.join(ALLOWED_IMAGE_TYPES)}",
        )

    # Check file extension
    file_ext = Path(file.filename or "").suffix.lower()
    if file_ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_IMAGE_EXTENSIONS)}",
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

    # Determine target path
    base_path = Path(item.destination_path)
    base_path.mkdir(parents=True, exist_ok=True)

    # Use standard filename from Jellyfin conventions
    target_filename = IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")
    target_ext = Path(target_filename).suffix
    base_name = Path(target_filename).stem
    target_path = base_path / target_filename

    # Determine output format
    format_map = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
    output_format = format_map.get(target_ext, "JPEG")

    # Remove old files of different extensions
    for ext in ALLOWED_IMAGE_EXTENSIONS:
        old_path = base_path / f"{base_name}{ext}"
        if old_path.exists() and old_path != target_path:
            old_path.unlink()

    # Read and resize the uploaded file
    content = await file.read()
    resized_content = resize_image_for_jellyfin(content, image_type, output_format)

    # Save the resized file
    with open(target_path, "wb") as f:
        f.write(resized_content)

    # Update database reference
    if image_type == "cover":
        item.cover_path = str(target_path)
    elif image_type == "backdrop":
        item.backdrop_path = str(target_path)

    await db.commit()

    return {
        "message": f"{image_type} image uploaded successfully",
        "path": str(target_path),
    }


@router.delete("/{item_id}/images/{image_type}")
async def delete_library_image(
    item_id: int,
    image_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete an image for a library item."""
    if image_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {', '.join(ALLOWED_IMAGE_TYPES)}",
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

    base_path = Path(item.destination_path)
    base_name = Path(IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")).stem
    deleted = False

    # Remove all extensions
    for ext in ALLOWED_IMAGE_EXTENSIONS:
        image_path = base_path / f"{base_name}{ext}"
        if image_path.exists():
            image_path.unlink()
            deleted = True

    # Clear database reference
    if image_type == "cover":
        item.cover_path = None
    elif image_type == "backdrop":
        item.backdrop_path = None

    await db.commit()

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found",
        )

    return {"message": f"{image_type} image deleted"}


# Season Images

@router.get("/{item_id}/seasons/{season_number}/images/{image_type}")
async def get_season_image(
    item_id: int,
    season_number: int,
    image_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Get an image for a season."""
    if image_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {', '.join(ALLOWED_IMAGE_TYPES)}",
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

    result = await db.execute(
        select(Season).where(
            Season.library_item_id == item_id,
            Season.season_number == season_number,
        )
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    image_path = get_image_path(item, image_type, season)

    if not image_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found",
        )

    return FileResponse(
        path=str(image_path),
        media_type=f"image/{image_path.suffix.lstrip('.')}",
    )


@router.post("/{item_id}/seasons/{season_number}/images/{image_type}")
async def upload_season_image(
    item_id: int,
    season_number: int,
    image_type: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload or replace an image for a season."""
    if image_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {', '.join(ALLOWED_IMAGE_TYPES)}",
        )

    file_ext = Path(file.filename or "").suffix.lower()
    if file_ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_IMAGE_EXTENSIONS)}",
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

    result = await db.execute(
        select(Season).where(
            Season.library_item_id == item_id,
            Season.season_number == season_number,
        )
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    # Determine target path
    base_path = Path(item.destination_path) / season.effective_folder_name
    base_path.mkdir(parents=True, exist_ok=True)

    # Use standard filename from Jellyfin conventions
    target_filename = IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")
    target_ext = Path(target_filename).suffix
    base_name = Path(target_filename).stem
    target_path = base_path / target_filename

    # Determine output format
    format_map = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
    output_format = format_map.get(target_ext, "JPEG")

    # Remove old files
    for ext in ALLOWED_IMAGE_EXTENSIONS:
        old_path = base_path / f"{base_name}{ext}"
        if old_path.exists() and old_path != target_path:
            old_path.unlink()

    # Read and resize the uploaded file
    content = await file.read()
    resized_content = resize_image_for_jellyfin(content, image_type, output_format)

    # Save the resized file
    with open(target_path, "wb") as f:
        f.write(resized_content)

    # Update database
    if image_type == "cover":
        season.cover_path = str(target_path)
    elif image_type == "backdrop":
        season.backdrop_path = str(target_path)

    await db.commit()

    return {
        "message": f"Season {image_type} image uploaded successfully",
        "path": str(target_path),
    }


@router.delete("/{item_id}/seasons/{season_number}/images/{image_type}")
async def delete_season_image(
    item_id: int,
    season_number: int,
    image_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Delete an image for a season."""
    if image_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image type. Allowed: {', '.join(ALLOWED_IMAGE_TYPES)}",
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

    result = await db.execute(
        select(Season).where(
            Season.library_item_id == item_id,
            Season.season_number == season_number,
        )
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    base_path = Path(item.destination_path) / season.effective_folder_name
    base_name = Path(IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")).stem
    deleted = False

    for ext in ALLOWED_IMAGE_EXTENSIONS:
        image_path = base_path / f"{base_name}{ext}"
        if image_path.exists():
            image_path.unlink()
            deleted = True

    if image_type == "cover":
        season.cover_path = None
    elif image_type == "backdrop":
        season.backdrop_path = None

    await db.commit()

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found",
        )

    return {"message": f"Season {image_type} image deleted"}


# ============================================================================
# NFO Management Endpoints
# ============================================================================

@router.get("/{item_id}/nfo")
async def get_library_nfo(
    item_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get NFO content for a library item (tvshow.nfo or movie.nfo)."""
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    base_path = Path(item.destination_path)
    nfo_filename = "tvshow.nfo" if item.item_type == "tv_show" else "movie.nfo"
    nfo_path = base_path / nfo_filename

    if not nfo_path.exists():
        # Return empty structure
        return {
            "exists": False,
            "path": str(nfo_path),
            "content": "",
        }

    content = nfo_path.read_text(encoding="utf-8")

    return {
        "exists": True,
        "path": str(nfo_path),
        "content": content,
    }


@router.put("/{item_id}/nfo")
async def update_library_nfo(
    item_id: int,
    nfo_content: dict,
    db: AsyncSession = Depends(get_db),
):
    """Update NFO content for a library item."""
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    content = nfo_content.get("content", "")

    base_path = Path(item.destination_path)
    base_path.mkdir(parents=True, exist_ok=True)

    nfo_filename = "tvshow.nfo" if item.item_type == "tv_show" else "movie.nfo"
    nfo_path = base_path / nfo_filename

    nfo_path.write_text(content, encoding="utf-8")

    return {
        "message": "NFO updated successfully",
        "path": str(nfo_path),
    }


@router.post("/{item_id}/nfo/generate")
async def generate_library_nfo(
    item_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Generate a new NFO file for a library item with default content."""
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    nfo_gen = NFOGenerator()
    base_path = Path(item.destination_path)

    if item.item_type == "tv_show":
        nfo_path = await nfo_gen.generate_show_nfo(
            show_path=base_path,
            title=item.name,
            year=item.year,
            plot=item.description,
        )
    else:
        # For movies, generate a movie.nfo
        nfo_path = base_path / "movie.nfo"
        # Use a simpler generation
        from xml.etree import ElementTree as ET
        from xml.dom import minidom

        root = ET.Element("movie")
        title_elem = ET.SubElement(root, "title")
        title_elem.text = item.name
        if item.year:
            year_elem = ET.SubElement(root, "year")
            year_elem.text = str(item.year)
        if item.description:
            plot_elem = ET.SubElement(root, "plot")
            plot_elem.text = item.description

        rough_string = ET.tostring(root, encoding="unicode")
        reparsed = minidom.parseString(rough_string)
        xml_string = reparsed.toprettyxml(indent="  ", encoding=None)

        nfo_path.write_text(xml_string, encoding="utf-8")

    return {
        "message": "NFO generated successfully",
        "path": str(nfo_path),
    }


# Episode NFO

@router.get("/{item_id}/files/{file_id}/nfo")
async def get_file_nfo(
    item_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get NFO content for a specific file."""
    result = await db.execute(
        select(MediaFile)
        .where(
            MediaFile.id == file_id,
            MediaFile.library_item_id == item_id,
        )
    )
    file = result.scalar_one_or_none()

    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    if not file.destination_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File has not been processed yet",
        )

    nfo_path = Path(file.destination_path).with_suffix(".nfo")

    if not nfo_path.exists():
        return {
            "exists": False,
            "path": str(nfo_path),
            "content": "",
        }

    content = nfo_path.read_text(encoding="utf-8")

    return {
        "exists": True,
        "path": str(nfo_path),
        "content": content,
    }


@router.put("/{item_id}/files/{file_id}/nfo")
async def update_file_nfo(
    item_id: int,
    file_id: int,
    nfo_content: dict,
    db: AsyncSession = Depends(get_db),
):
    """Update NFO content for a specific file."""
    result = await db.execute(
        select(MediaFile)
        .where(
            MediaFile.id == file_id,
            MediaFile.library_item_id == item_id,
        )
    )
    file = result.scalar_one_or_none()

    if not file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    if not file.destination_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File has not been processed yet",
        )

    content = nfo_content.get("content", "")
    nfo_path = Path(file.destination_path).with_suffix(".nfo")

    nfo_path.write_text(content, encoding="utf-8")

    # Update file record
    file.nfo_path = str(nfo_path)
    await db.commit()

    return {
        "message": "NFO updated successfully",
        "path": str(nfo_path),
    }


# Get all images info for an item

@router.get("/{item_id}/images")
async def list_library_images(
    item_id: int,
    db: AsyncSession = Depends(get_db),
):
    """List all available images for a library item."""
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    base_path = Path(item.destination_path)
    images = {}

    for image_type in ALLOWED_IMAGE_TYPES:
        base_name = Path(IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")).stem
        for ext in ALLOWED_IMAGE_EXTENSIONS:
            image_path = base_path / f"{base_name}{ext}"
            if image_path.exists():
                images[image_type] = {
                    "exists": True,
                    "path": str(image_path),
                    "url": f"/api/library/{item_id}/images/{image_type}",
                }
                break
        else:
            images[image_type] = {
                "exists": False,
                "path": None,
                "url": None,
            }

    return images


@router.get("/{item_id}/seasons/{season_number}/images")
async def list_season_images(
    item_id: int,
    season_number: int,
    db: AsyncSession = Depends(get_db),
):
    """List all available images for a season."""
    result = await db.execute(
        select(LibraryItem).where(LibraryItem.id == item_id)
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Library item not found",
        )

    result = await db.execute(
        select(Season).where(
            Season.library_item_id == item_id,
            Season.season_number == season_number,
        )
    )
    season = result.scalar_one_or_none()

    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Season not found",
        )

    base_path = Path(item.destination_path) / season.effective_folder_name
    images = {}

    for image_type in ALLOWED_IMAGE_TYPES:
        base_name = Path(IMAGE_FILENAMES.get(image_type, f"{image_type}.jpg")).stem
        for ext in ALLOWED_IMAGE_EXTENSIONS:
            image_path = base_path / f"{base_name}{ext}"
            if image_path.exists():
                images[image_type] = {
                    "exists": True,
                    "path": str(image_path),
                    "url": f"/api/library/{item_id}/seasons/{season_number}/images/{image_type}",
                }
                break
        else:
            images[image_type] = {
                "exists": False,
                "path": None,
                "url": None,
            }

    return images
