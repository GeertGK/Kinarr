"""File processor service for moving and organizing media files."""

import asyncio
import json
import logging
import re
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import (
    ActionHistory,
    LibraryItem,
    MonitoredFolder,
    MediaFile,
    Season,
)
from app.services.screenshot import ScreenshotGenerator
from app.services.nfo_generator import NFOGenerator
from app.services.metadata_images import MetadataImageGenerator

logger = logging.getLogger(__name__)
settings = get_settings()


class FileProcessor:
    """Handles file processing, moving, and organization."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.screenshot_gen = ScreenshotGenerator()
        self.nfo_gen = NFOGenerator()
        self.metadata_img_gen = MetadataImageGenerator()

    async def wait_for_file_stability(
        self, path: Path, stability_seconds: int | None = None
    ) -> bool:
        """Wait for file size to stabilize before processing."""
        if stability_seconds is None:
            stability_seconds = settings.file_stability_seconds

        if not path.exists():
            return False

        last_size = -1
        stable_count = 0

        while stable_count < stability_seconds:
            try:
                current_size = path.stat().st_size
                if current_size == last_size:
                    stable_count += 1
                else:
                    stable_count = 0
                    last_size = current_size
                await asyncio.sleep(1)
            except (OSError, FileNotFoundError):
                return False

        return True

    def is_supported_file(self, path: Path) -> bool:
        """Check if file has a supported extension."""
        return path.suffix.lower() in settings.supported_extensions_list

    def detect_content_type(self, filename: str) -> dict:
        """Detect content type from filename.

        Returns dict with:
        - type: 'episode', 'part', 'single'
        - season: int or None
        - episode: int or None
        - part: int or None
        """
        # Episode patterns: S01E01, 1x01, S01E01-part1
        episode_patterns = [
            r"[Ss](\d{1,2})[Ee](\d{1,2})",  # S01E01
            r"(\d{1,2})x(\d{2})",  # 1x01
        ]

        for pattern in episode_patterns:
            match = re.search(pattern, filename)
            if match:
                season = int(match.group(1))
                episode = int(match.group(2))

                # Check for part number after episode
                part_match = re.search(r"[-._]?(?:part|pt|cd|dvd|disc|disk)[-._]?(\d+)", filename, re.IGNORECASE)
                part = int(part_match.group(1)) if part_match else None

                return {
                    "type": "episode",
                    "season": season,
                    "episode": episode,
                    "part": part,
                }

        # Part patterns for multi-part content: -1, -2, -part1, -cd1, .pt2
        part_patterns = [
            r"[-._](\d+)$",  # -1, .2 at end
            r"[-._](?:part|pt|cd|dvd|disc|disk)[-._]?(\d+)",  # -part1, -cd1
        ]

        # Check filename without extension
        stem = Path(filename).stem

        for pattern in part_patterns:
            match = re.search(pattern, stem, re.IGNORECASE)
            if match:
                return {
                    "type": "part",
                    "season": None,
                    "episode": None,
                    "part": int(match.group(1)),
                }

        return {
            "type": "single",
            "season": None,
            "episode": None,
            "part": None,
        }

    async def process_media_file(
        self,
        media_file: MediaFile,
        library_item: LibraryItem,
    ) -> MediaFile:
        """Process a MediaFile: move, generate screenshots/NFO, update record."""
        source_path = Path(media_file.source_path)

        if not source_path.exists():
            logger.error(f"Source file not found: {source_path}")
            media_file.status = "rejected"
            media_file.match_reason = "Source file not found"
            await self.db.commit()
            return media_file

        if not self.is_supported_file(source_path):
            logger.warning(f"Unsupported file type: {source_path}")
            media_file.status = "rejected"
            media_file.match_reason = "Unsupported file type"
            await self.db.commit()
            return media_file

        # Wait for file to be fully written
        if not await self.wait_for_file_stability(source_path):
            logger.error(f"File not stable or disappeared: {source_path}")
            media_file.status = "rejected"
            media_file.match_reason = "File not stable"
            await self.db.commit()
            return media_file

        # Get or create season for TV shows
        season = None
        if library_item.item_type == "tv_show":
            if media_file.season_id:
                result = await self.db.execute(
                    select(Season).where(Season.id == media_file.season_id)
                )
                season = result.scalar_one_or_none()

            if not season:
                # Get or create Season 01
                season_num = media_file.episode_number // 100 if media_file.episode_number and media_file.episode_number > 100 else 1
                result = await self.db.execute(
                    select(Season).where(
                        Season.library_item_id == library_item.id,
                        Season.season_number == season_num,
                    )
                )
                season = result.scalar_one_or_none()

                if not season:
                    # Extract season name from Gemini suggestion if available
                    season_name = None
                    if media_file.suggested_match:
                        try:
                            match_data = json.loads(media_file.suggested_match)
                            gemini_data = match_data.get("gemini_suggestion", {})
                            season_name = gemini_data.get("season_name")
                        except (json.JSONDecodeError, TypeError):
                            pass

                    season = Season(
                        library_item_id=library_item.id,
                        season_number=season_num,
                        name=season_name,  # AI-interpreted season title
                    )
                    self.db.add(season)
                    await self.db.flush()

                media_file.season_id = season.id

            # Auto-assign episode number if not set
            if media_file.episode_number is None:
                result = await self.db.execute(
                    select(func.max(MediaFile.episode_number))
                    .where(
                        MediaFile.library_item_id == library_item.id,
                        MediaFile.season_id == season.id,
                        MediaFile.status == "processed",
                    )
                )
                max_ep = result.scalar()
                media_file.episode_number = (max_ep or 0) + 1

        # Build destination path
        dest_path, new_filename = self._build_destination_path(
            source_path=source_path,
            library_item=library_item,
            season=season,
            episode_number=media_file.episode_number,
            part_number=media_file.part_number,
            title=media_file.title,
        )

        # Create destination directory
        dest_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            # Move the file
            shutil.move(str(source_path), str(dest_path))
            logger.info(f"Moved file: {source_path} -> {dest_path}")

            # Get video duration
            duration = await self._get_video_duration(dest_path)

            # Generate metadata images (cover, backdrop, logo) for folders
            await self._generate_metadata_images(library_item, season, dest_path)

            # Generate screenshots/thumbnails based on Jellyfin conventions
            screenshot_paths: list[str] = []
            if library_item.generate_screenshots:
                if library_item.item_type == "tv_show":
                    # TV Episodes: single thumbnail named "filename-thumb.jpg"
                    thumb = await self.metadata_img_gen.generate_episode_thumbnail(dest_path)
                    if thumb:
                        screenshot_paths = [str(thumb)]
                else:
                    # Movies: poster.jpg, backdrop.jpg in movie folder
                    screenshots = await self.screenshot_gen.generate_screenshots(
                        dest_path, duration
                    )
                    screenshot_paths = [str(p) for p in screenshots]

            # Generate NFO if enabled
            nfo_path: str | None = None
            if library_item.generate_nfo:
                nfo = await self.nfo_gen.generate_nfo(
                    dest_path,
                    title=media_file.title or source_path.stem,
                    show_name=library_item.name if library_item.item_type == "tv_show" else None,
                    season_number=season.season_number if season else None,
                    episode_number=media_file.episode_number,
                )
                if nfo:
                    nfo_path = str(nfo)

            # Update media file record
            media_file.destination_path = str(dest_path)
            media_file.new_filename = new_filename
            media_file.duration_seconds = duration
            media_file.screenshot_paths = json.dumps(screenshot_paths) if screenshot_paths else None
            media_file.nfo_path = nfo_path
            media_file.status = "processed"
            media_file.processed_at = datetime.utcnow()

            # Record action for undo
            action = ActionHistory(
                action_type="move",
                entity_type="file",
                action_data=json.dumps({
                    "source": str(source_path),
                    "destination": str(dest_path),
                }),
                undo_data=json.dumps({
                    "source": str(dest_path),
                    "destination": str(source_path),
                }),
            )
            self.db.add(action)

            await self.db.commit()
            await self.db.refresh(media_file)

            return media_file

        except Exception as e:
            logger.error(f"Error processing file {source_path}: {e}")
            await self.db.rollback()
            # Try to move file back if it was moved
            if dest_path.exists() and not source_path.exists():
                try:
                    shutil.move(str(dest_path), str(source_path))
                except Exception:
                    pass
            raise

    def _build_destination_path(
        self,
        source_path: Path,
        library_item: LibraryItem,
        season: Season | None = None,
        episode_number: int | None = None,
        part_number: int | None = None,
        title: str | None = None,
    ) -> tuple[Path, str]:
        """Build the destination path based on Jellyfin naming conventions.

        TV Shows: Shows/Series Name (Year)/Season 01/Series Name S01E01[-part-X].ext
        Movies: Movies/Movie Name (Year)/Movie Name (Year)[-partX].ext
        """
        base_path = Path(library_item.destination_path)
        extension = source_path.suffix

        if library_item.item_type == "tv_show":
            # TV: Shows/Series Name (Year)/Season XX/Series Name S##E##[-part-X].ext

            # Get show folder name (already includes year if set)
            show_folder = library_item.effective_folder_name

            # Season folder: "Season 01" format (Jellyfin requirement)
            season_num = season.season_number if season else 1
            season_folder = season.effective_folder_name if season else f"Season {season_num:02d}"

            # Episode filename: "Series Name S01E01[-part-X].ext"
            ep_num = episode_number if episode_number is not None else 1
            ep_prefix = f"{self._sanitize_filename(library_item.name)} S{season_num:02d}E{ep_num:02d}"

            if part_number:
                new_filename = f"{ep_prefix}-part-{part_number}{extension}"
            elif title:
                new_filename = f"{ep_prefix} - {self._sanitize_filename(title)}{extension}"
            else:
                new_filename = f"{ep_prefix}{extension}"

            dest_path = base_path / season_folder / new_filename

        else:
            # Movie: Movies/Movie Name (Year)/Movie Name (Year)[-partX].ext
            # Jellyfin requirement: folder and file must have same name

            folder_name = library_item.effective_folder_name

            if part_number:
                new_filename = f"{folder_name}-part{part_number}{extension}"
            else:
                new_filename = f"{folder_name}{extension}"

            dest_path = base_path / new_filename

        # Handle filename conflicts
        dest_path = self._handle_conflict(dest_path)
        new_filename = dest_path.name

        return dest_path, new_filename

    def _extract_year(self, text: str) -> int | None:
        """Extract a 4-digit year from text."""
        patterns = [
            r"\((\d{4})\)",      # (2023)
            r"\.(\d{4})\.",      # .2023.
            r"[\s_-](\d{4})[\s_-]",  # -2023-
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                year = int(match.group(1))
                if 1900 <= year <= 2100:
                    return year
        return None

    def _handle_conflict(self, path: Path) -> Path:
        """Handle filename conflicts by adding a counter."""
        if not path.exists():
            return path

        base = path.stem
        extension = path.suffix
        parent = path.parent
        counter = 1

        while True:
            new_path = parent / f"{base} ({counter}){extension}"
            if not new_path.exists():
                return new_path
            counter += 1

    def _sanitize_filename(self, name: str) -> str:
        """Sanitize a string for use as a filename."""
        # Remove or replace invalid characters
        invalid_chars = '<>:"/\\|?*'
        result = name
        for char in invalid_chars:
            result = result.replace(char, "")
        return result.strip()

    async def _get_video_duration(self, path: Path) -> int | None:
        """Get video duration in seconds using ffprobe."""
        try:
            import ffmpeg

            probe = ffmpeg.probe(str(path))
            duration = float(probe["format"]["duration"])
            return int(duration)
        except Exception as e:
            logger.warning(f"Could not get duration for {path}: {e}")
            return None

    async def _generate_metadata_images(
        self,
        library_item: LibraryItem,
        season: Season | None,
        dest_path: Path,
    ) -> None:
        """Generate metadata images for the library item and season folders.

        For TV Shows:
        - Show folder: cover.jpg, backdrop.webp, thumbnail.jpg
        - Season folder: cover.jpg, backdrop.webp
        - Episode: {filename}-thumb.jpg (handled separately)

        For Movies:
        - Movie folder: cover.jpg, backdrop.webp

        Note: library_item.destination_path already includes the item folder name
        (e.g., /media/organized/Shows/Show Name (2024))
        """
        try:
            if library_item.item_type == "tv_show":
                # Show folder is the destination_path itself
                show_folder = Path(library_item.destination_path)

                # Generate show-level images (now includes backdrop)
                show_images = await self.metadata_img_gen.generate_show_images(
                    show_path=show_folder,
                    show_name=library_item.name,
                    year=library_item.year,
                )

                # Update library item with cover and backdrop paths if generated
                if "cover" in show_images and not library_item.cover_path:
                    library_item.cover_path = str(show_images["cover"])
                if "backdrop" in show_images and not library_item.backdrop_path:
                    library_item.backdrop_path = str(show_images["backdrop"])

                # Generate season-level images and NFO
                if season:
                    season_folder = show_folder / season.effective_folder_name
                    season_images = await self.metadata_img_gen.generate_season_images(
                        season_path=season_folder,
                        show_name=library_item.name,
                        season_number=season.season_number,
                        season_name=season.name,
                    )

                    # Update season with cover/backdrop paths if generated
                    if "cover" in season_images and not season.cover_path:
                        season.cover_path = str(season_images["cover"])
                    if "backdrop" in season_images and not season.backdrop_path:
                        season.backdrop_path = str(season_images["backdrop"])

                    # Generate season.nfo if it doesn't exist yet
                    season_nfo_path = season_folder / "season.nfo"
                    if not season_nfo_path.exists() and library_item.generate_nfo:
                        await self.nfo_gen.generate_season_nfo(
                            season_path=season_folder,
                            season_number=season.season_number,
                            title=season.name,  # AI-interpreted meaningful title
                        )

            else:
                # Movie: destination_path already includes the movie folder
                movie_folder = Path(library_item.destination_path)

                movie_images = await self.metadata_img_gen.generate_movie_images(
                    movie_path=movie_folder,
                    movie_name=library_item.name,
                    year=library_item.year,
                )

                # Update library item with paths if generated
                if "cover" in movie_images and not library_item.cover_path:
                    library_item.cover_path = str(movie_images["cover"])
                if "backdrop" in movie_images and not library_item.backdrop_path:
                    library_item.backdrop_path = str(movie_images["backdrop"])

        except Exception as e:
            logger.warning(f"Failed to generate metadata images: {e}")

    async def undo_action(self, action_id: int) -> bool:
        """Undo a recorded action."""
        result = await self.db.execute(
            select(ActionHistory).where(
                ActionHistory.id == action_id,
                ActionHistory.undone == False,
            )
        )
        action = result.scalar_one_or_none()

        if not action:
            return False

        try:
            undo_data = json.loads(action.undo_data)

            if action.action_type == "move":
                source = Path(undo_data["source"])
                destination = Path(undo_data["destination"])

                if source.exists():
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(source), str(destination))

                    # Remove the media file record
                    if action.entity_id:
                        result = await self.db.execute(
                            select(MediaFile).where(
                                MediaFile.id == action.entity_id
                            )
                        )
                        media_file = result.scalar_one_or_none()
                        if media_file:
                            await self.db.delete(media_file)

            action.undone = True
            action.undone_at = datetime.utcnow()
            await self.db.commit()

            return True

        except Exception as e:
            logger.error(f"Error undoing action {action_id}: {e}")
            await self.db.rollback()
            return False
