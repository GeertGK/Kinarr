"""Scan service for managing folder scans with progress tracking."""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Callable, Awaitable
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_maker
from app.models import MonitoredFolder, MediaFile, LibraryItem, AppSettings
from app.services.file_processor import FileProcessor
from app.services.matcher import FileMatcher
from app.services.gemini_classifier import GeminiClassifier
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ScanStatus(str, Enum):
    PENDING = "pending"
    SCANNING = "scanning"
    CLASSIFYING = "classifying"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ScanProgress:
    """Tracks progress of a scan operation."""
    id: str
    status: ScanStatus = ScanStatus.PENDING
    total_files: int = 0
    processed_files: int = 0
    new_matches: int = 0
    ai_classified: int = 0
    current_file: str = ""
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None
    monitor_ids: list[int] = field(default_factory=list)

    @property
    def progress_percent(self) -> int:
        if self.total_files == 0:
            return 0
        return int((self.processed_files / self.total_files) * 100)


class ScanService:
    """Service for managing folder scans with progress tracking."""

    def __init__(self):
        self._active_scans: dict[str, ScanProgress] = {}

    def get_scan(self, scan_id: str) -> ScanProgress | None:
        """Get scan progress by ID."""
        return self._active_scans.get(scan_id)

    def get_active_scans(self) -> list[ScanProgress]:
        """Get all active scans."""
        return [
            scan for scan in self._active_scans.values()
            if scan.status in (ScanStatus.PENDING, ScanStatus.SCANNING, ScanStatus.CLASSIFYING)
        ]

    async def start_scan(
        self,
        monitor_ids: list[int] | None = None,
        skip_stability_check: bool = True,
    ) -> str:
        """Start a scan operation.

        Args:
            monitor_ids: Specific monitors to scan, or None for all enabled monitors
            skip_stability_check: Skip file stability wait for faster scanning (default True for manual scans)

        Returns:
            Scan ID for tracking progress
        """
        scan_id = str(uuid.uuid4())[:8]
        progress = ScanProgress(
            id=scan_id,
            status=ScanStatus.PENDING,
            started_at=datetime.utcnow(),
        )
        self._active_scans[scan_id] = progress

        # Start scan in background
        asyncio.create_task(self._run_scan(scan_id, monitor_ids, skip_stability_check))

        return scan_id

    async def _run_scan(
        self,
        scan_id: str,
        monitor_ids: list[int] | None = None,
        skip_stability_check: bool = True,
    ):
        """Run the actual scan operation."""
        progress = self._active_scans.get(scan_id)
        if not progress:
            return

        try:
            progress.status = ScanStatus.SCANNING

            async with async_session_maker() as db:
                # Get monitors to scan
                if monitor_ids:
                    result = await db.execute(
                        select(MonitoredFolder).where(
                            MonitoredFolder.id.in_(monitor_ids),
                            MonitoredFolder.enabled == True
                        )
                    )
                else:
                    result = await db.execute(
                        select(MonitoredFolder).where(MonitoredFolder.enabled == True)
                    )
                monitors = result.scalars().all()

                if not monitors:
                    progress.status = ScanStatus.COMPLETED
                    progress.completed_at = datetime.utcnow()
                    return

                progress.monitor_ids = [m.id for m in monitors]

                # Collect all files to process
                files_to_process: list[tuple[Path, MonitoredFolder]] = []
                for monitor in monitors:
                    path = Path(monitor.path)
                    if not path.exists():
                        continue

                    if monitor.recursive:
                        files = list(path.rglob("*"))
                    else:
                        files = list(path.glob("*"))

                    for file_path in files:
                        if file_path.is_file() and self._is_supported(file_path):
                            files_to_process.append((file_path, monitor))

                progress.total_files = len(files_to_process)

                # Process each file
                processor = FileProcessor(db)
                matcher = FileMatcher(db)

                unmatched_files: list[MediaFile] = []

                for file_path, monitor in files_to_process:
                    progress.current_file = file_path.name

                    try:
                        # Check if already tracked
                        existing = await db.execute(
                            select(MediaFile).where(MediaFile.source_path == str(file_path))
                        )
                        if existing.scalar_one_or_none():
                            progress.processed_files += 1
                            continue

                        # Skip stability check for manual scans (faster)
                        if not skip_stability_check:
                            if not await processor.wait_for_file_stability(file_path):
                                progress.processed_files += 1
                                continue

                        # Try to match
                        match_result = await matcher.match_file(file_path)

                        if match_result.library_item and match_result.confidence >= settings.confidence_medium:
                            # Good match found
                            if match_result.library_item.auto_process and match_result.confidence >= match_result.library_item.confidence_threshold:
                                media_file = await matcher.create_media_file_from_match(file_path, match_result)
                                await processor.process_media_file(media_file, match_result.library_item)

                                if monitor.delete_after_processing:
                                    try:
                                        file_path.unlink()
                                    except Exception as e:
                                        logger.error(f"Failed to delete source: {e}")
                            else:
                                media_file = await matcher.queue_for_approval(file_path, match_result)
                                if not match_result.library_item:
                                    unmatched_files.append(media_file)

                            progress.new_matches += 1
                        else:
                            # No match - queue for approval
                            media_file = await matcher.queue_for_approval(file_path, match_result)
                            unmatched_files.append(media_file)

                    except Exception as e:
                        logger.error(f"Error processing {file_path}: {e}")

                    progress.processed_files += 1

                # AI Classification phase
                if unmatched_files:
                    progress.status = ScanStatus.CLASSIFYING
                    progress.current_file = "Running AI classification..."

                    await self._run_ai_classification(db, unmatched_files, progress)

                progress.status = ScanStatus.COMPLETED
                progress.completed_at = datetime.utcnow()
                progress.current_file = ""

        except Exception as e:
            logger.error(f"Scan {scan_id} failed: {e}")
            if progress:
                progress.status = ScanStatus.FAILED
                progress.error = str(e)
                progress.completed_at = datetime.utcnow()

    async def _run_ai_classification(
        self,
        db: AsyncSession,
        files: list[MediaFile],
        progress: ScanProgress
    ):
        """Run AI classification on unmatched files."""
        # Get API key from database
        result = await db.execute(
            select(AppSettings).where(AppSettings.key == "gemini_api_key")
        )
        db_setting = result.scalar_one_or_none()
        api_key = db_setting.value if db_setting else settings.gemini_api_key

        if not api_key:
            logger.info("Gemini API key not configured, skipping AI classification")
            return

        # Get existing library items for matching
        result = await db.execute(select(LibraryItem))
        library_items = {item.name.lower(): item for item in result.scalars().all()}

        gemini = GeminiClassifier(api_key_override=api_key)

        # Process in batches of 10
        batch_size = 10
        for i in range(0, len(files), batch_size):
            batch = files[i:i + batch_size]
            filenames = [f.original_filename for f in batch]

            try:
                batch_result = await gemini.classify_batch(filenames)

                for j, classification in enumerate(batch_result.results):
                    if j < len(batch):
                        media_file = batch[j]

                        # Check if AI suggestion matches existing library item
                        matched_item = None
                        if classification.show_name:
                            show_name_lower = classification.show_name.lower()
                            matched_item = library_items.get(show_name_lower)

                            # Also try partial matches
                            if not matched_item:
                                for name, item in library_items.items():
                                    if show_name_lower in name or name in show_name_lower:
                                        matched_item = item
                                        break

                        # Update media file with AI classification
                        from dataclasses import asdict
                        import json

                        suggested_match = {
                            "library_item_id": matched_item.id if matched_item else None,
                            "library_item_name": matched_item.name if matched_item else None,
                            "season_number": classification.season_number,
                            "episode_number": classification.episode_number,
                            "part_number": classification.part_number,
                            "title": classification.episode_title,
                            "gemini_suggestion": asdict(classification),
                        }

                        media_file.suggested_match = json.dumps(suggested_match)
                        media_file.confidence = classification.confidence
                        media_file.matched_by = "gemini"

                        if matched_item:
                            media_file.library_item_id = matched_item.id

                        progress.ai_classified += 1

                await db.commit()

            except Exception as e:
                logger.error(f"AI classification batch failed: {e}")

    def _is_supported(self, file_path: Path) -> bool:
        """Check if file extension is supported."""
        return file_path.suffix.lower() in settings.supported_extensions_list

    def cleanup_old_scans(self):
        """Remove completed scans older than 1 hour."""
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(hours=1)

        to_remove = [
            scan_id for scan_id, scan in self._active_scans.items()
            if scan.completed_at and scan.completed_at < cutoff
        ]

        for scan_id in to_remove:
            del self._active_scans[scan_id]


# Global instance
_scan_service: ScanService | None = None


def get_scan_service() -> ScanService:
    """Get the global scan service instance."""
    global _scan_service
    if _scan_service is None:
        _scan_service = ScanService()
    return _scan_service
