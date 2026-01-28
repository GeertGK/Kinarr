"""Media files API endpoints."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import MediaFile, LibraryItem, Season, AppSettings
from app.schemas.media_file import (
    MediaFileResponse,
    MediaFileListResponse,
    BulkAssignRequest,
    MoveSeasonRequest,
    BulkDecideRequest,
    CreateItemFromFileRequest,
    MediaFileUpdate,
    SuggestedMatch,
    AlternativeMatch,
)
from app.config import get_settings
from app.services.gemini_classifier import GeminiClassifier
from dataclasses import asdict

router = APIRouter()
settings = get_settings()


def build_media_file_response(f: MediaFile) -> MediaFileResponse:
    """Build a MediaFileResponse from a MediaFile model."""
    screenshot_paths = []
    if f.screenshot_paths:
        try:
            screenshot_paths = json.loads(f.screenshot_paths)
        except json.JSONDecodeError:
            pass

    suggested_match = None
    if f.suggested_match:
        try:
            sm = json.loads(f.suggested_match)
            suggested_match = SuggestedMatch(**sm)
        except (json.JSONDecodeError, TypeError):
            pass

    alternatives = []
    if f.alternatives:
        try:
            alts = json.loads(f.alternatives)
            alternatives = [AlternativeMatch(**a) for a in alts]
        except (json.JSONDecodeError, TypeError):
            pass

    # Check if the physical file exists
    file_exists = True
    if f.status == "processed" and f.destination_path:
        file_exists = Path(f.destination_path).exists()
    elif f.status in ["pending", "matched"] and f.source_path:
        file_exists = Path(f.source_path).exists()

    return MediaFileResponse(
        id=f.id,
        library_item_id=f.library_item_id,
        library_item_name=f.library_item.name if f.library_item else None,
        season_id=f.season_id,
        season_number=f.season.season_number if f.season else None,
        source_path=f.source_path,
        original_filename=f.original_filename,
        destination_path=f.destination_path,
        new_filename=f.new_filename,
        file_exists=file_exists,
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
        suggested_match=suggested_match,
        alternatives=alternatives,
        created_at=f.created_at,
        processed_at=f.processed_at,
    )


@router.get("", response_model=MediaFileListResponse)
async def list_files(
    status_filter: str | None = None,
    library_item_id: int | None = None,
    season_id: int | None = None,
    skip: int = 0,
    limit: int = 50,
    sort_by: Literal["created_at", "processed_at", "filename", "file_size"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    db: AsyncSession = Depends(get_db),
):
    """List all files with optional filtering."""
    query = (
        select(MediaFile)
        .options(selectinload(MediaFile.library_item))
        .options(selectinload(MediaFile.season))
    )

    # Apply filters
    if status_filter:
        query = query.where(MediaFile.status == status_filter)
    if library_item_id is not None:
        query = query.where(MediaFile.library_item_id == library_item_id)
    if season_id is not None:
        query = query.where(MediaFile.season_id == season_id)

    # Apply sorting
    sort_column = {
        "created_at": MediaFile.created_at,
        "processed_at": MediaFile.processed_at,
        "filename": MediaFile.original_filename,
        "file_size": MediaFile.file_size,
    }[sort_by]

    if sort_order == "desc":
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(sort_column)

    # Get total count
    count_query = select(func.count(MediaFile.id))
    if status_filter:
        count_query = count_query.where(MediaFile.status == status_filter)
    if library_item_id is not None:
        count_query = count_query.where(MediaFile.library_item_id == library_item_id)
    if season_id is not None:
        count_query = count_query.where(MediaFile.season_id == season_id)

    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    # Execute query with pagination (limit=0 means no limit)
    if limit > 0:
        result = await db.execute(query.offset(skip).limit(limit))
    else:
        result = await db.execute(query.offset(skip))
    files = result.scalars().all()

    items = [build_media_file_response(f) for f in files]
    return MediaFileListResponse(items=items, total=total)


@router.get("/pending", response_model=MediaFileListResponse)
async def list_pending_files(
    skip: int = 0,
    limit: int = 500,
    db: AsyncSession = Depends(get_db),
):
    """List pending and rejected files awaiting approval or reassignment.

    Default limit is 500 to load all pending files at once for the UI.
    Pass limit=0 to load all files without limit.
    """
    # Include both pending and rejected files so rejected files can be reassigned
    query = (
        select(MediaFile)
        .options(selectinload(MediaFile.library_item))
        .options(selectinload(MediaFile.season))
        .where(MediaFile.status.in_(["pending", "rejected"]))
        .order_by(desc(MediaFile.created_at))
    )

    count_result = await db.execute(
        select(func.count(MediaFile.id)).where(MediaFile.status.in_(["pending", "rejected"]))
    )
    total = count_result.scalar() or 0

    # Apply pagination only if limit > 0
    if limit > 0:
        result = await db.execute(query.offset(skip).limit(limit))
    else:
        result = await db.execute(query.offset(skip))
    files = result.scalars().all()

    items = [build_media_file_response(f) for f in files]
    return MediaFileListResponse(items=items, total=total)


@router.get("/pending/count")
async def get_pending_count(
    db: AsyncSession = Depends(get_db),
):
    """Get count of pending and rejected files."""
    result = await db.execute(
        select(func.count(MediaFile.id)).where(MediaFile.status.in_(["pending", "rejected"]))
    )
    count = result.scalar() or 0
    return {"pending_count": count}


@router.get("/{file_id}", response_model=MediaFileResponse)
async def get_file(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a file by ID."""
    result = await db.execute(
        select(MediaFile)
        .options(selectinload(MediaFile.library_item))
        .options(selectinload(MediaFile.season))
        .where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    return build_media_file_response(f)


@router.get("/{file_id}/screenshot")
async def get_file_screenshot(
    file_id: int,
    index: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """Get screenshot for a media file."""
    result = await db.execute(
        select(MediaFile).where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    # Parse screenshot paths
    screenshot_paths = []
    if f.screenshot_paths:
        try:
            screenshot_paths = json.loads(f.screenshot_paths)
        except json.JSONDecodeError:
            pass

    if not screenshot_paths:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No screenshots available",
        )

    if index >= len(screenshot_paths):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Screenshot index {index} not found",
        )

    screenshot_path = Path(screenshot_paths[index])
    if not screenshot_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenshot file not found",
        )

    # Determine media type
    suffix = screenshot_path.suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    media_type = media_types.get(suffix, "image/jpeg")

    return FileResponse(screenshot_path, media_type=media_type)


@router.patch("/{file_id}", response_model=MediaFileResponse)
async def update_file(
    file_id: int,
    data: MediaFileUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a media file's assignment (library item, season, episode, etc.)."""
    result = await db.execute(
        select(MediaFile)
        .options(selectinload(MediaFile.library_item))
        .options(selectinload(MediaFile.season))
        .where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    # Update library item if provided
    if data.library_item_id is not None:
        if data.library_item_id == 0:
            # Unassign from library item
            f.library_item_id = None
            f.season_id = None
        else:
            # Verify library item exists
            item_result = await db.execute(
                select(LibraryItem).where(LibraryItem.id == data.library_item_id)
            )
            item = item_result.scalar_one_or_none()
            if not item:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Library item not found",
                )
            f.library_item_id = data.library_item_id

    # Update season if provided
    if data.season_id is not None:
        if data.season_id == 0:
            # Unassign from season
            f.season_id = None
        else:
            # Verify season exists and belongs to library item
            season_result = await db.execute(
                select(Season).where(Season.id == data.season_id)
            )
            season = season_result.scalar_one_or_none()
            if not season:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Season not found",
                )
            # If library item is set, verify season belongs to it
            if f.library_item_id and season.library_item_id != f.library_item_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Season doesn't belong to the assigned library item",
                )
            f.season_id = data.season_id

    # Update episode number
    if data.episode_number is not None:
        f.episode_number = data.episode_number if data.episode_number > 0 else None

    # Update part number
    if data.part_number is not None:
        f.part_number = data.part_number if data.part_number > 0 else None

    # Update title
    if data.title is not None:
        f.title = data.title if data.title.strip() else None

    # Update year
    if data.year is not None:
        f.year = data.year if data.year > 0 else None

    # Mark as manually matched if assigned to a library item
    if f.library_item_id:
        f.matched_by = "manual"
        f.confidence = 1.0
        if f.status == "pending":
            f.status = "matched"

    await db.commit()
    await db.refresh(f)

    # Reload with relationships
    result = await db.execute(
        select(MediaFile)
        .options(selectinload(MediaFile.library_item))
        .options(selectinload(MediaFile.season))
        .where(MediaFile.id == file_id)
    )
    f = result.scalar_one()

    return build_media_file_response(f)


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a file record (does not delete the actual file)."""
    result = await db.execute(
        select(MediaFile).where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    await db.delete(f)
    await db.commit()


@router.post("/bulk-assign")
async def bulk_assign_files(
    data: BulkAssignRequest,
    db: AsyncSession = Depends(get_db),
):
    """Assign multiple files to a library item."""
    # Verify library item exists
    item_result = await db.execute(
        select(LibraryItem)
        .options(selectinload(LibraryItem.seasons))
        .where(LibraryItem.id == data.library_item_id)
    )
    item = item_result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Library item not found",
        )

    # Verify season if provided
    season = None
    if data.season_id:
        season_result = await db.execute(
            select(Season).where(Season.id == data.season_id)
        )
        season = season_result.scalar_one_or_none()
        if not season or season.library_item_id != item.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Season not found or doesn't belong to this library item",
            )

    # Get next episode number for TV shows
    next_episode = 1
    if item.item_type == "tv_show" and data.auto_episode_numbers:
        if season:
            # Get max episode for this season
            result = await db.execute(
                select(func.max(MediaFile.episode_number))
                .where(
                    MediaFile.library_item_id == item.id,
                    MediaFile.season_id == season.id,
                    MediaFile.status == "processed",
                )
            )
            max_ep = result.scalar()
            next_episode = (max_ep or 0) + 1

    # Get files and assign
    files_result = await db.execute(
        select(MediaFile)
        .where(MediaFile.id.in_(data.file_ids))
        .order_by(MediaFile.original_filename)
    )
    files = files_result.scalars().all()

    assigned_count = 0
    for f in files:
        f.library_item_id = item.id
        f.season_id = season.id if season else None
        f.status = "matched"
        f.matched_by = "manual"
        f.confidence = 1.0

        if item.item_type == "tv_show" and data.auto_episode_numbers:
            f.episode_number = next_episode
            next_episode += 1

        assigned_count += 1

    await db.commit()
    return {"message": f"Assigned {assigned_count} files to {item.name}"}


@router.post("/{file_id}/move-season")
async def move_file_to_season(
    file_id: int,
    data: MoveSeasonRequest,
    db: AsyncSession = Depends(get_db),
):
    """Move a file to a different season."""
    # Get file
    file_result = await db.execute(
        select(MediaFile)
        .options(selectinload(MediaFile.library_item))
        .where(MediaFile.id == file_id)
    )
    f = file_result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    if not f.library_item or f.library_item.item_type != "tv_show":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not part of a TV show",
        )

    # Verify season
    season_result = await db.execute(
        select(Season).where(Season.id == data.season_id)
    )
    season = season_result.scalar_one_or_none()

    if not season or season.library_item_id != f.library_item_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Season not found or doesn't belong to this library item",
        )

    f.season_id = season.id
    if data.new_episode_number is not None:
        f.episode_number = data.new_episode_number

    await db.commit()
    return {"message": f"Moved file to Season {season.season_number}"}


@router.post("/pending/bulk-decide")
async def bulk_decide_pending(
    data: BulkDecideRequest,
    db: AsyncSession = Depends(get_db),
):
    """Bulk approve or reject pending files."""
    from app.services.file_processor import FileProcessor
    from pathlib import Path

    # Get files
    files_result = await db.execute(
        select(MediaFile)
        .where(
            MediaFile.id.in_(data.file_ids),
            MediaFile.status.in_(["pending", "rejected"]),
        )
        .order_by(MediaFile.original_filename)
    )
    files = list(files_result.scalars().all())

    if not files:
        return {"message": "No pending files found", "processed": 0, "rejected": 0}

    if data.action == "reject":
        for f in files:
            f.status = "rejected"
        await db.commit()
        return {"message": f"Rejected {len(files)} files", "rejected": len(files)}

    # Approve: need library item
    if not data.library_item_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Library item ID required for approval",
        )

    item_result = await db.execute(
        select(LibraryItem)
        .options(selectinload(LibraryItem.seasons))
        .where(LibraryItem.id == data.library_item_id)
    )
    item = item_result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Library item not found",
        )

    # Create any new seasons and build file->season mapping
    file_to_season_id: dict[int, int] = {}  # file_id -> season_id

    if data.seasons_to_create and item.item_type == "tv_show":
        from app.services.metadata_images import MetadataImageGenerator
        from app.services.nfo_generator import NFOGenerator

        metadata_gen = MetadataImageGenerator()
        nfo_gen = NFOGenerator()
        item_folder = Path(item.destination_path)

        for season_data in data.seasons_to_create:
            # Check if season already exists
            existing_season_result = await db.execute(
                select(Season).where(
                    Season.library_item_id == item.id,
                    Season.season_number == season_data.season_number,
                )
            )
            season = existing_season_result.scalar_one_or_none()

            if not season:
                # Create new season
                season = Season(
                    library_item_id=item.id,
                    season_number=season_data.season_number,
                    name=season_data.season_name,
                )
                db.add(season)
                await db.flush()

                # Generate season images and NFO
                season_folder = item_folder / season.effective_folder_name
                try:
                    await metadata_gen.generate_season_images(
                        season_path=season_folder,
                        show_name=item.name,
                        season_number=season.season_number,
                        season_name=season.name,
                    )
                    await nfo_gen.generate_season_nfo(
                        season_path=season_folder,
                        season_number=season.season_number,
                        title=season.name,
                    )
                except Exception as e:
                    # Log but don't fail on metadata generation errors
                    import logging
                    logging.warning(f"Failed to generate season metadata: {e}")

            # Map files to this season
            for file_id in season_data.file_ids:
                file_to_season_id[file_id] = season.id

    # Build per-file assignment map
    file_assignment_map = {}
    if data.file_assignments:
        for assignment in data.file_assignments:
            file_assignment_map[assignment.file_id] = assignment

    # Get season if provided (default for all files)
    default_season = None
    if data.season_id:
        season_result = await db.execute(
            select(Season).where(Season.id == data.season_id)
        )
        default_season = season_result.scalar_one_or_none()

    # Get existing episode numbers per season to check for duplicates
    existing_episodes: dict[int, set[int]] = {}  # season_id -> set of episode numbers
    if item.item_type == "tv_show":
        result = await db.execute(
            select(MediaFile.season_id, MediaFile.episode_number)
            .where(
                MediaFile.library_item_id == item.id,
                MediaFile.status == "processed",
                MediaFile.episode_number.isnot(None),
            )
        )
        for row in result.all():
            season_id, ep_num = row
            if season_id not in existing_episodes:
                existing_episodes[season_id] = set()
            existing_episodes[season_id].add(ep_num)

    # Track episode numbers we're about to use (to prevent duplicates within this batch)
    pending_episodes: dict[int, set[int]] = {}  # season_id -> set of episode numbers

    processor = FileProcessor(db)
    processed_count = 0
    errors = []
    duplicates = []

    for f in files:
        source_path = Path(f.source_path)
        if not source_path.exists():
            f.status = "rejected"
            errors.append({"file": f.original_filename, "error": "Source file no longer exists"})
            continue

        # Check file size - skip 0 byte files
        try:
            file_size = source_path.stat().st_size
            if file_size == 0:
                errors.append({"file": f.original_filename, "error": "File is empty (0 bytes) - still being copied?"})
                continue
        except OSError:
            errors.append({"file": f.original_filename, "error": "Cannot read file"})
            continue

        # Get per-file assignment or use defaults
        assignment = file_assignment_map.get(f.id)

        # Determine season: 1) from seasons_to_create mapping, 2) from assignment, 3) from default
        if f.id in file_to_season_id:
            file_season_id = file_to_season_id[f.id]
        elif assignment and assignment.season_id:
            file_season_id = assignment.season_id
        elif default_season:
            file_season_id = default_season.id
        else:
            file_season_id = None

        file_episode = assignment.episode_number if assignment and assignment.episode_number else None

        # If no episode number provided, get from suggested_match or auto-assign
        if file_episode is None and item.item_type == "tv_show":
            # Try to get from suggested match
            if f.suggested_match:
                try:
                    sm = json.loads(f.suggested_match) if isinstance(f.suggested_match, str) else f.suggested_match
                    file_episode = sm.get('episode_number') or (sm.get('gemini_suggestion') or {}).get('episode_number')
                except:
                    pass

            # If still no episode, auto-assign
            if file_episode is None and data.auto_episode_numbers:
                # Find next available episode number for this season
                used_in_season = existing_episodes.get(file_season_id, set()) | pending_episodes.get(file_season_id, set())
                file_episode = 1
                while file_episode in used_in_season:
                    file_episode += 1

        # Check for duplicate episode in this season
        if item.item_type == "tv_show" and file_episode is not None and file_season_id is not None:
            existing_in_season = existing_episodes.get(file_season_id, set())
            pending_in_season = pending_episodes.get(file_season_id, set())

            if file_episode in existing_in_season:
                duplicates.append({
                    "file": f.original_filename,
                    "episode": file_episode,
                    "error": f"Episode {file_episode} already exists in this season"
                })
                continue

            if file_episode in pending_in_season:
                duplicates.append({
                    "file": f.original_filename,
                    "episode": file_episode,
                    "error": f"Episode {file_episode} is already being added in this batch"
                })
                continue

            # Mark this episode as pending
            if file_season_id not in pending_episodes:
                pending_episodes[file_season_id] = set()
            pending_episodes[file_season_id].add(file_episode)

        f.library_item_id = item.id
        f.season_id = file_season_id
        f.episode_number = file_episode
        f.matched_by = "manual"
        f.confidence = 1.0

        try:
            await processor.process_media_file(f, item)
            processed_count += 1
        except Exception as e:
            errors.append({"file": f.original_filename, "error": str(e)})

    response = {
        "message": f"Processed {processed_count} files",
        "processed": processed_count,
        "errors": errors,
    }

    if duplicates:
        response["duplicates"] = duplicates
        response["message"] += f", {len(duplicates)} skipped (duplicate episodes)"

    return response


@router.post("/pending/create-item")
async def create_item_from_pending(
    data: CreateItemFromFileRequest,
    db: AsyncSession = Depends(get_db),
):
    """Create a new library item from pending files and process them."""
    import re
    from pathlib import Path
    from app.api.library import get_destination_path, ensure_folder_exists
    from app.services.file_processor import FileProcessor
    from app.services.metadata_images import MetadataImageGenerator
    from app.services.nfo_generator import NFOGenerator

    # Check if name already exists
    existing = await db.execute(
        select(LibraryItem).where(LibraryItem.name == data.name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Library item with this name already exists",
        )

    # Get files
    files_result = await db.execute(
        select(MediaFile)
        .where(
            MediaFile.id.in_(data.file_ids),
            MediaFile.status == "pending",
        )
        .order_by(MediaFile.original_filename)
    )
    files = list(files_result.scalars().all())

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No pending files found",
        )

    # Generate regex pattern from first filename if not provided
    regex_pattern = data.regex_pattern
    if not regex_pattern and files:
        # Simple pattern: escape special chars, replace numbers with \d+
        filename = files[0].original_filename
        base = Path(filename).stem
        # Escape regex special characters except for word boundaries
        escaped = re.escape(base)
        # Replace escaped numbers with \d+
        regex_pattern = re.sub(r'\\d+', r'\\d+', escaped)

    # Validate regex pattern if provided
    patterns = []
    if regex_pattern:
        try:
            re.compile(regex_pattern)
            patterns = [regex_pattern]
        except re.error as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid regex pattern: {e}",
            )

    # Create destination path
    destination_path = get_destination_path(data.name, data.item_type, data.year)
    ensure_folder_exists(destination_path)

    # Create library item
    item = LibraryItem(
        name=data.name,
        item_type=data.item_type,
        regex_patterns=json.dumps(patterns) if patterns else None,
        destination_path=destination_path,
        year=data.year,
    )
    db.add(item)
    await db.flush()

    # Create seasons and map files
    processor = FileProcessor(db)
    processed_count = 0
    errors = []
    season_map: dict[int, Season] = {}  # file_id -> Season

    if data.item_type == "tv_show":
        if data.seasons and len(data.seasons) > 0:
            # Create seasons from the provided list
            for season_data in data.seasons:
                season = Season(
                    library_item_id=item.id,
                    season_number=season_data.number,
                    name=season_data.name if season_data.name else None,
                )
                db.add(season)
                await db.flush()

                # Map files to this season
                for file_id in season_data.file_ids:
                    season_map[file_id] = season
        else:
            # Default: create Season 01
            season = Season(
                library_item_id=item.id,
                season_number=1,
            )
            db.add(season)
            await db.flush()
            # All files go to this season
            for f in files:
                season_map[f.id] = season

    # Generate metadata images for the library item and all seasons
    # Note: destination_path already includes the item folder name
    # (e.g., /media/organized/Shows/Show Name (2024))
    metadata_gen = MetadataImageGenerator()
    item_folder = Path(destination_path)

    if data.item_type == "movie":
        await metadata_gen.generate_movie_images(
            movie_path=item_folder,
            movie_name=data.name,
            year=data.year,
        )
    else:
        # TV Show: generate show images
        await metadata_gen.generate_show_images(
            show_path=item_folder,
            show_name=data.name,
            year=data.year,
        )
        # Generate season images and NFO for each season
        nfo_gen = NFOGenerator()
        for season in set(season_map.values()):
            season_folder = item_folder / season.effective_folder_name
            await metadata_gen.generate_season_images(
                season_path=season_folder,
                show_name=data.name,
                season_number=season.season_number,
                season_name=season.name,
            )
            # Generate season.nfo with AI-interpreted title
            await nfo_gen.generate_season_nfo(
                season_path=season_folder,
                season_number=season.season_number,
                title=season.name,  # AI-interpreted meaningful title
            )

    # Process files with their assigned seasons
    # Group files by season for episode numbering
    files_by_season: dict[int, list[MediaFile]] = {}
    for f in files:
        season = season_map.get(f.id)
        season_id = season.id if season else 0
        if season_id not in files_by_season:
            files_by_season[season_id] = []
        files_by_season[season_id].append(f)

    # Sort files within each season by filename for consistent episode numbering
    for season_id in files_by_season:
        files_by_season[season_id].sort(key=lambda x: x.original_filename)

    # Process each file
    for season_id, season_files in files_by_season.items():
        next_episode = 1
        for f in season_files:
            season = season_map.get(f.id)
            f.library_item_id = item.id
            f.season_id = season.id if season else None
            f.matched_by = "manual"
            f.confidence = 1.0

            if data.item_type == "tv_show":
                # Use suggested episode number if available, otherwise auto-assign
                suggested_ep = None
                if f.suggested_match:
                    try:
                        sm = json.loads(f.suggested_match) if isinstance(f.suggested_match, str) else f.suggested_match
                        suggested_ep = sm.get('episode_number') or sm.get('gemini_suggestion', {}).get('episode_number')
                    except:
                        pass

                f.episode_number = suggested_ep if suggested_ep else next_episode
                next_episode = max(next_episode, (f.episode_number or 0) + 1)

            # Check if source file exists
            source_path = Path(f.source_path)
            if not source_path.exists():
                f.status = "rejected"
                errors.append({"file": f.original_filename, "error": "Source file no longer exists"})
                continue

            # Process the file (move, rename, generate screenshots/NFO)
            try:
                await processor.process_media_file(f, item)
                processed_count += 1
            except Exception as e:
                errors.append({"file": f.original_filename, "error": str(e)})

    await db.refresh(item)

    return {
        "message": f"Created {data.item_type} '{data.name}' with {processed_count} files processed",
        "library_item_id": item.id,
        "processed": processed_count,
        "errors": errors,
    }


@router.get("/stats/summary")
async def get_stats(
    db: AsyncSession = Depends(get_db),
):
    """Get summary statistics for files."""
    # Total processed files
    result = await db.execute(
        select(func.count(MediaFile.id)).where(MediaFile.status == "processed")
    )
    total_files = result.scalar() or 0

    # Total pending files
    result = await db.execute(
        select(func.count(MediaFile.id)).where(MediaFile.status == "pending")
    )
    pending_files = result.scalar() or 0

    # Total size
    result = await db.execute(
        select(func.sum(MediaFile.file_size)).where(MediaFile.status == "processed")
    )
    total_size = result.scalar() or 0

    # Files by library item
    result = await db.execute(
        select(
            LibraryItem.name,
            LibraryItem.item_type,
            func.count(MediaFile.id).label("count"),
        )
        .join(MediaFile, LibraryItem.id == MediaFile.library_item_id)
        .where(MediaFile.status == "processed")
        .group_by(LibraryItem.id)
    )
    by_library_item = [
        {"name": row[0], "type": row[1], "count": row[2]}
        for row in result.all()
    ]

    # Recent files count (last 24 hours)
    yesterday = datetime.utcnow() - timedelta(days=1)
    result = await db.execute(
        select(func.count(MediaFile.id))
        .where(
            MediaFile.processed_at >= yesterday,
            MediaFile.status == "processed",
        )
    )
    recent_count = result.scalar() or 0

    return {
        "total_files": total_files,
        "pending_files": pending_files,
        "total_size": total_size,
        "recent_count": recent_count,
        "by_library_item": by_library_item,
    }


async def _get_gemini_api_key(db: AsyncSession) -> str | None:
    """Get Gemini API key from database or settings."""
    result = await db.execute(
        select(AppSettings).where(AppSettings.key == "gemini_api_key")
    )
    db_setting = result.scalar_one_or_none()
    return db_setting.value if db_setting else settings.gemini_api_key


@router.post("/{file_id}/rescan")
async def rescan_file(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Re-scan a pending file to update its size and metadata."""
    result = await db.execute(
        select(MediaFile).where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    source_path = Path(f.source_path)
    if not source_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source file no longer exists",
        )

    # Update file size
    try:
        new_size = source_path.stat().st_size
        f.file_size = new_size

        if new_size == 0:
            await db.commit()
            return {
                "message": "File is still empty (0 bytes)",
                "file_size": 0,
                "status": "incomplete"
            }

        await db.commit()
        return {
            "message": "File rescanned successfully",
            "file_size": new_size,
            "status": "ready"
        }
    except OSError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reading file: {str(e)}",
        )


@router.post("/rescan-pending")
async def rescan_all_pending(
    db: AsyncSession = Depends(get_db),
):
    """Re-scan all pending files to update sizes and remove missing files."""
    result = await db.execute(
        select(MediaFile).where(MediaFile.status.in_(["pending", "rejected"]))
    )
    files = result.scalars().all()

    updated = 0
    removed = 0
    still_empty = 0

    for f in files:
        source_path = Path(f.source_path)
        if not source_path.exists():
            await db.delete(f)
            removed += 1
        else:
            try:
                new_size = source_path.stat().st_size
                if new_size != f.file_size:
                    f.file_size = new_size
                    updated += 1
                if new_size == 0:
                    still_empty += 1
            except OSError:
                pass

    await db.commit()

    return {
        "message": f"Rescanned {len(files)} files",
        "updated": updated,
        "removed": removed,
        "still_empty": still_empty,
    }


@router.post("/{file_id}/reset-to-pending")
async def reset_file_to_pending(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Reset a file back to pending status.

    Works for rejected files, matched files, or "processed" files that were
    never actually moved (still in source folder).
    """
    result = await db.execute(
        select(MediaFile).where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    # Don't allow resetting files that were actually processed and moved
    if f.status == "processed" and f.destination_path and f.processed_at:
        # Check if the destination file exists
        if Path(f.destination_path).exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot reset a file that has been processed and moved. Delete it first.",
            )

    f.status = "pending"
    f.library_item_id = None
    f.season_id = None
    f.episode_number = None
    f.destination_path = None
    f.new_filename = None
    f.processed_at = None
    await db.commit()

    return {"message": "File reset to pending"}


@router.post("/{file_id}/undo-processing")
async def undo_file_processing(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Undo file processing: move file back to source, delete screenshots/NFO.

    This moves the file from the sorted location back to its original location
    and removes any generated files (screenshots, NFO).
    """
    import shutil

    result = await db.execute(
        select(MediaFile).where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    if f.status != "processed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not processed",
        )

    if not f.destination_path or not Path(f.destination_path).exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Destination file not found",
        )

    if not f.source_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Original source path unknown",
        )

    try:
        dest_path = Path(f.destination_path)
        source_path = Path(f.source_path)

        # Ensure source directory exists
        source_path.parent.mkdir(parents=True, exist_ok=True)

        # Move file back to source
        shutil.move(str(dest_path), str(source_path))

        # Delete screenshots
        if f.screenshot_paths:
            try:
                screenshot_paths = json.loads(f.screenshot_paths)
                for sp in screenshot_paths:
                    sp_path = Path(sp)
                    if sp_path.exists():
                        sp_path.unlink()
            except (json.JSONDecodeError, Exception):
                pass

        # Delete NFO file
        if f.nfo_path:
            nfo_path = Path(f.nfo_path)
            if nfo_path.exists():
                nfo_path.unlink()

        # Reset file record
        f.status = "pending"
        f.library_item_id = None
        f.season_id = None
        f.episode_number = None
        f.destination_path = None
        f.new_filename = None
        f.processed_at = None
        f.screenshot_paths = None
        f.nfo_path = None
        f.duration_seconds = None

        await db.commit()

        return {
            "message": "File moved back to source and reset to pending",
            "source_path": str(source_path),
        }

    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to undo processing: {str(e)}",
        )


@router.post("/{file_id}/process")
async def process_single_file(
    file_id: int,
    library_item_id: int,
    season_id: int | None = None,
    episode_number: int | None = None,
    create_season_number: int | None = None,
    create_season_name: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Process a single pending file: move to destination, generate screenshots/NFO.

    Can optionally create a new season if create_season_number is provided.
    Validates that episode_number doesn't already exist in the season.
    """
    from app.services.file_processor import FileProcessor
    from pathlib import Path as FilePath

    # Get the file
    result = await db.execute(
        select(MediaFile).where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    if f.status not in ["pending", "matched", "rejected"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File has invalid status for processing: {f.status}",
        )

    # Verify source file exists
    if not FilePath(f.source_path).exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source file does not exist",
        )

    # Get library item
    item_result = await db.execute(
        select(LibraryItem)
        .options(selectinload(LibraryItem.seasons))
        .where(LibraryItem.id == library_item_id)
    )
    item = item_result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Library item not found",
        )

    # Handle season for TV shows
    season = None
    if item.item_type == "tv_show":
        if create_season_number is not None:
            # Check if season already exists
            existing_result = await db.execute(
                select(Season).where(
                    Season.library_item_id == item.id,
                    Season.season_number == create_season_number,
                )
            )
            season = existing_result.scalar_one_or_none()

            if not season:
                # Create new season
                season = Season(
                    library_item_id=item.id,
                    season_number=create_season_number,
                    name=create_season_name,
                )
                db.add(season)
                await db.flush()
        elif season_id:
            # Use existing season
            season_result = await db.execute(
                select(Season).where(Season.id == season_id)
            )
            season = season_result.scalar_one_or_none()

            if not season or season.library_item_id != item.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Season not found or doesn't belong to this library item",
                )
        else:
            # Default to Season 1
            season_result = await db.execute(
                select(Season).where(
                    Season.library_item_id == item.id,
                    Season.season_number == 1,
                )
            )
            season = season_result.scalar_one_or_none()

            if not season:
                season = Season(
                    library_item_id=item.id,
                    season_number=1,
                )
                db.add(season)
                await db.flush()

        # Validate episode number if provided
        if episode_number is not None and season:
            existing_ep = await db.execute(
                select(MediaFile).where(
                    MediaFile.library_item_id == item.id,
                    MediaFile.season_id == season.id,
                    MediaFile.episode_number == episode_number,
                    MediaFile.status == "processed",
                    MediaFile.id != file_id,
                )
            )
            if existing_ep.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Episode {episode_number} already exists in this season",
                )

    # Update file assignment
    f.library_item_id = item.id
    f.season_id = season.id if season else None
    f.episode_number = episode_number
    f.matched_by = "manual"
    f.confidence = 1.0

    await db.flush()

    # Process the file
    processor = FileProcessor(db)
    try:
        processed_file = await processor.process_media_file(f, item)
        return {
            "message": "File processed successfully",
            "destination_path": processed_file.destination_path,
            "new_filename": processed_file.new_filename,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process file: {str(e)}",
        )


@router.get("/{file_id}/check-episode")
async def check_episode_exists(
    file_id: int,
    library_item_id: int,
    season_id: int,
    episode_number: int,
    db: AsyncSession = Depends(get_db),
):
    """Check if an episode number already exists in a season."""
    existing = await db.execute(
        select(MediaFile).where(
            MediaFile.library_item_id == library_item_id,
            MediaFile.season_id == season_id,
            MediaFile.episode_number == episode_number,
            MediaFile.status == "processed",
            MediaFile.id != file_id,
        )
    )
    existing_file = existing.scalar_one_or_none()

    return {
        "exists": existing_file is not None,
        "existing_filename": existing_file.original_filename if existing_file else None,
    }


@router.post("/{file_id}/reanalyze")
async def reanalyze_file(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Re-run Gemini analysis on a specific pending file."""
    # Get API key from database
    api_key = await _get_gemini_api_key(db)

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gemini AI is not enabled or configured",
        )

    # Get the file
    result = await db.execute(
        select(MediaFile).where(MediaFile.id == file_id)
    )
    f = result.scalar_one_or_none()

    if not f:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    # Run Gemini classification
    gemini = GeminiClassifier(api_key_override=api_key)
    classification = await gemini.classify_file(f.original_filename)

    # Update suggested_match with new Gemini suggestion
    suggested_match = {
        "library_item_id": None,
        "library_item_name": None,
        "season_number": classification.season_number,
        "episode_number": classification.episode_number,
        "part_number": classification.part_number,
        "title": classification.episode_title,
        "gemini_suggestion": asdict(classification),
    }

    f.suggested_match = json.dumps(suggested_match)
    f.confidence = classification.confidence
    f.matched_by = "gemini"

    await db.commit()

    return {
        "message": "File reanalyzed successfully",
        "classification": asdict(classification),
    }


@router.post("/analyze-batch")
async def analyze_batch(
    file_ids: list[int],
    db: AsyncSession = Depends(get_db),
):
    """Analyze multiple files and detect related files using two-pass AI analysis.

    Pass 1: AI sees ALL filenames to identify relationships and groupings
    Pass 2: Detailed classification per group (chunked to avoid rate limits)

    This approach ensures the AI can detect patterns across ALL files while
    still being mindful of API limitations.
    """
    # Get API key from database
    api_key = await _get_gemini_api_key(db)

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gemini AI is not enabled or configured",
        )

    if not file_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file IDs provided",
        )

    # Get files
    result = await db.execute(
        select(MediaFile).where(MediaFile.id.in_(file_ids))
    )
    files = list(result.scalars().all())

    if not files:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No files found",
        )

    # Collect filenames and map
    file_id_map = {f.original_filename: f for f in files}
    all_filenames = [f.original_filename for f in files]

    # Run two-pass classification
    gemini = GeminiClassifier(api_key_override=api_key)
    batch_result = await gemini.classify_batch_two_pass(
        all_filenames,
        chunk_size=25,
        delay_seconds=0.5,
    )

    # Update files with classifications
    updated_count = 0
    for i, classification in enumerate(batch_result.results):
        if i < len(all_filenames):
            f = file_id_map.get(all_filenames[i])
            if f:
                suggested_match = {
                    "library_item_id": None,
                    "library_item_name": None,
                    "season_number": classification.season_number,
                    "episode_number": classification.episode_number,
                    "part_number": classification.part_number,
                    "title": classification.episode_title,
                    "gemini_suggestion": asdict(classification),
                }
                f.suggested_match = json.dumps(suggested_match)
                f.confidence = classification.confidence
                f.matched_by = "gemini"
                updated_count += 1

    await db.commit()

    # Convert groups from indices to file IDs for the response
    groups_with_context = []
    for group_indices in batch_result.groups:
        group_files = []
        for idx in group_indices:
            if idx < len(all_filenames):
                filename = all_filenames[idx]
                f = file_id_map.get(filename)
                if f:
                    group_files.append({
                        "file_id": f.id,
                        "filename": filename,
                    })
        if group_files:
            groups_with_context.append(group_files)

    return {
        "message": f"Analyzed {updated_count} files with two-pass AI grouping",
        "results": [asdict(r) for r in batch_result.results],
        "groups": groups_with_context,
        "group_count": len(batch_result.groups),
    }
