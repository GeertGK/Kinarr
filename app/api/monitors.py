"""Monitored folders API endpoints."""

from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import MonitoredFolder, LibraryItem
from app.schemas.monitored_folder import (
    MonitoredFolderCreate,
    MonitoredFolderUpdate,
    MonitoredFolderResponse,
)
from app.services.processing_manager import get_processing_manager
from app.services.scan_service import get_scan_service, ScanStatus

router = APIRouter()


@router.get("", response_model=list[MonitoredFolderResponse])
async def list_monitors(
    library_item_id: int | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List all monitored folders, optionally filtered by library item."""
    query = select(MonitoredFolder).options(selectinload(MonitoredFolder.library_item))

    if library_item_id is not None:
        query = query.where(MonitoredFolder.library_item_id == library_item_id)

    result = await db.execute(query)
    folders = result.scalars().all()

    return [
        MonitoredFolderResponse(
            id=folder.id,
            path=folder.path,
            library_item_id=folder.library_item_id,
            enabled=folder.enabled,
            recursive=folder.recursive,
            delete_after_processing=folder.delete_after_processing,
            created_at=folder.created_at,
            last_scan_at=folder.last_scan_at,
            library_item_name=folder.library_item.name if folder.library_item else None,
        )
        for folder in folders
    ]


@router.post("", response_model=MonitoredFolderResponse, status_code=status.HTTP_201_CREATED)
async def create_monitor(
    data: MonitoredFolderCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new monitored folder."""
    # Check if path already monitored
    result = await db.execute(
        select(MonitoredFolder).where(MonitoredFolder.path == data.path)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This path is already being monitored",
        )

    # Validate library item exists if specified
    library_item_name = None
    if data.library_item_id:
        result = await db.execute(
            select(LibraryItem).where(LibraryItem.id == data.library_item_id)
        )
        library_item = result.scalar_one_or_none()
        if not library_item:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Library item not found",
            )
        library_item_name = library_item.name

    # Validate path is not root or empty
    if not data.path or data.path.strip() in ("/", "\\"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path cannot be root directory. Use a specific folder like /media/source",
        )

    # Validate path exists
    path = Path(data.path)
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Path does not exist: {data.path}. Make sure the folder is mounted in Docker.",
        )
    if not path.is_dir():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path is not a directory",
        )

    folder = MonitoredFolder(**data.model_dump())
    db.add(folder)
    await db.commit()
    await db.refresh(folder)

    # Start watching if enabled
    if folder.enabled:
        manager = get_processing_manager()
        await manager.start_monitor(folder.id)

    return MonitoredFolderResponse(
        id=folder.id,
        path=folder.path,
        library_item_id=folder.library_item_id,
        enabled=folder.enabled,
        recursive=folder.recursive,
        delete_after_processing=folder.delete_after_processing,
        created_at=folder.created_at,
        last_scan_at=folder.last_scan_at,
        library_item_name=library_item_name,
    )


@router.get("/{monitor_id}", response_model=MonitoredFolderResponse)
async def get_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a monitored folder by ID."""
    result = await db.execute(
        select(MonitoredFolder)
        .options(selectinload(MonitoredFolder.library_item))
        .where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored folder not found",
        )

    return MonitoredFolderResponse(
        id=folder.id,
        path=folder.path,
        library_item_id=folder.library_item_id,
        enabled=folder.enabled,
        recursive=folder.recursive,
        delete_after_processing=folder.delete_after_processing,
        created_at=folder.created_at,
        last_scan_at=folder.last_scan_at,
        library_item_name=folder.library_item.name if folder.library_item else None,
    )


@router.put("/{monitor_id}", response_model=MonitoredFolderResponse)
async def update_monitor(
    monitor_id: int,
    data: MonitoredFolderUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a monitored folder."""
    result = await db.execute(
        select(MonitoredFolder)
        .options(selectinload(MonitoredFolder.library_item))
        .where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored folder not found",
        )

    # Validate path if being changed
    if data.path and data.path != folder.path:
        # Validate path is not root or empty
        if data.path.strip() in ("/", "\\"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Path cannot be root directory. Use a specific folder like /media/source",
            )

        path = Path(data.path)
        if not path.exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Path does not exist: {data.path}. Make sure the folder is mounted in Docker.",
            )
        if not path.is_dir():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Path is not a directory",
            )

    # Track if we need to restart the watcher
    old_enabled = folder.enabled
    old_path = folder.path
    old_recursive = folder.recursive

    # Update fields
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(folder, field, value)

    await db.commit()
    await db.refresh(folder)

    # Handle watcher state changes
    manager = get_processing_manager()
    path_changed = data.path and data.path != old_path
    recursive_changed = data.recursive is not None and data.recursive != old_recursive
    enabled_changed = data.enabled is not None and data.enabled != old_enabled

    if enabled_changed or path_changed or recursive_changed:
        if folder.enabled:
            # Restart watcher with new settings
            await manager.restart_monitor(folder.id)
        else:
            # Stop watcher if disabled
            await manager.stop_monitor(folder.id)

    # Refresh library item relationship
    result = await db.execute(
        select(MonitoredFolder)
        .options(selectinload(MonitoredFolder.library_item))
        .where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one()

    return MonitoredFolderResponse(
        id=folder.id,
        path=folder.path,
        library_item_id=folder.library_item_id,
        enabled=folder.enabled,
        recursive=folder.recursive,
        delete_after_processing=folder.delete_after_processing,
        created_at=folder.created_at,
        last_scan_at=folder.last_scan_at,
        library_item_name=folder.library_item.name if folder.library_item else None,
    )


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a monitored folder."""
    result = await db.execute(
        select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored folder not found",
        )

    # Stop watching before deleting
    manager = get_processing_manager()
    await manager.stop_monitor(monitor_id)

    await db.delete(folder)
    await db.commit()


@router.post("/{monitor_id}/scan")
async def scan_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Trigger a scan of a monitored folder."""
    result = await db.execute(
        select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored folder not found",
        )

    # Update last scan time
    folder.last_scan_at = datetime.utcnow()
    await db.commit()

    # Trigger actual scan via processing manager
    manager = get_processing_manager()
    files_found = await manager.scan_monitor(monitor_id)

    return {"message": "Scan completed", "path": folder.path, "files_found": files_found}


@router.get("/{monitor_id}/status")
async def get_monitor_status(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get the status of a monitored folder's watcher."""
    result = await db.execute(
        select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored folder not found",
        )

    manager = get_processing_manager()
    is_active = manager.is_monitor_active(monitor_id)

    return {
        "monitor_id": monitor_id,
        "path": folder.path,
        "enabled": folder.enabled,
        "library_item_id": folder.library_item_id,
        "watching": is_active,
    }


@router.post("/{monitor_id}/start")
async def start_monitor_watcher(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Manually start the watcher for a monitor."""
    result = await db.execute(
        select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored folder not found",
        )

    if not folder.enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Monitor is disabled. Enable it first.",
        )

    manager = get_processing_manager()

    if manager.is_monitor_active(monitor_id):
        return {"message": "Watcher already running", "watching": True}

    success = await manager.start_monitor(monitor_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start watcher. Check logs for details.",
        )

    return {"message": "Watcher started", "watching": True}


@router.post("/{monitor_id}/stop")
async def stop_monitor_watcher(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Manually stop the watcher for a monitor."""
    result = await db.execute(
        select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitored folder not found",
        )

    manager = get_processing_manager()
    await manager.stop_monitor(monitor_id)

    return {"message": "Watcher stopped", "watching": False}


@router.post("/scan-all")
async def scan_all_monitors():
    """Start a scan of all enabled monitors with progress tracking."""
    scan_service = get_scan_service()
    scan_id = await scan_service.start_scan()

    return {
        "scan_id": scan_id,
        "message": "Scan started",
        "status_url": f"/api/monitors/scan/{scan_id}",
    }


@router.get("/scan/{scan_id}")
async def get_scan_status(scan_id: str):
    """Get the status of a scan operation."""
    scan_service = get_scan_service()
    progress = scan_service.get_scan(scan_id)

    if not progress:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found",
        )

    return {
        "scan_id": progress.id,
        "status": progress.status.value,
        "total_files": progress.total_files,
        "processed_files": progress.processed_files,
        "progress_percent": progress.progress_percent,
        "new_matches": progress.new_matches,
        "ai_classified": progress.ai_classified,
        "current_file": progress.current_file,
        "started_at": progress.started_at.isoformat() if progress.started_at else None,
        "completed_at": progress.completed_at.isoformat() if progress.completed_at else None,
        "error": progress.error,
    }


@router.get("/scans/active")
async def get_active_scans():
    """Get all active scan operations."""
    scan_service = get_scan_service()
    scans = scan_service.get_active_scans()

    return [
        {
            "scan_id": scan.id,
            "status": scan.status.value,
            "progress_percent": scan.progress_percent,
            "current_file": scan.current_file,
        }
        for scan in scans
    ]
