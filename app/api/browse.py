"""Directory browser API for navigating the filesystem."""

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.settings import get_setting

router = APIRouter()


class DirectoryEntry(BaseModel):
    """A directory entry."""
    name: str
    path: str
    is_dir: bool = True


class DirectoryContents(BaseModel):
    """Contents of a directory."""
    path: str
    parent: str | None
    entries: list[DirectoryEntry]
    can_go_up: bool


@router.get("", response_model=DirectoryContents)
async def browse_directory(
    path: str = Query("/", description="Directory path to browse"),
    restrict_to_source: bool = Query(False, description="Restrict browsing to default source directory"),
):
    """Browse directory contents.

    Lists only directories (no files) for folder selection.
    If restrict_to_source is True, only allows browsing within the default source directory.
    """
    # Normalize and resolve the path
    try:
        browse_path = Path(path).resolve()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid path")

    # Handle restriction to source directory
    if restrict_to_source:
        source_dir = await get_setting("default_source_dir", "/media/source")
        source_path = Path(source_dir).resolve()

        # Ensure the browse path is within the source directory
        try:
            browse_path.relative_to(source_path)
        except ValueError:
            # Path is not within source directory, redirect to source
            browse_path = source_path

    # Verify path exists and is a directory
    if not browse_path.exists():
        raise HTTPException(status_code=404, detail="Directory not found")

    if not browse_path.is_dir():
        raise HTTPException(status_code=400, detail="Path is not a directory")

    # List directory contents (directories only)
    entries: list[DirectoryEntry] = []
    try:
        for item in sorted(browse_path.iterdir(), key=lambda x: x.name.lower()):
            if item.is_dir() and not item.name.startswith('.'):
                entries.append(DirectoryEntry(
                    name=item.name,
                    path=str(item),
                    is_dir=True,
                ))
    except PermissionError:
        raise HTTPException(status_code=403, detail="Permission denied")
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Error reading directory: {e}")

    # Determine parent directory
    parent = str(browse_path.parent) if browse_path.parent != browse_path else None

    # Check if we can go up
    can_go_up = parent is not None
    if restrict_to_source and parent:
        source_dir = await get_setting("default_source_dir", "/media/source")
        source_path = Path(source_dir).resolve()
        try:
            Path(parent).resolve().relative_to(source_path)
        except ValueError:
            # Parent is outside source directory
            can_go_up = False
            parent = None

    return DirectoryContents(
        path=str(browse_path),
        parent=parent,
        entries=entries,
        can_go_up=can_go_up,
    )
