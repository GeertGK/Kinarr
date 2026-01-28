"""Processing manager that coordinates file watching and processing."""

import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_maker
from app.models import MonitoredFolder, LibraryItem, MediaFile
from app.services.watcher import get_watcher
from app.services.file_processor import FileProcessor
from app.services.matcher import FileMatcher
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ProcessingManager:
    """Manages the coordination between file watching and processing."""

    def __init__(self):
        self.watcher = get_watcher()

    async def _create_file_callback(self, monitor_id: int, skip_stability_check: bool = False):
        """Create a callback function for file events from a specific monitor."""

        async def callback(file_path: Path):
            """Handle a new file detected by the watcher."""
            logger.info(f"Processing file from monitor {monitor_id}: {file_path}")

            async with async_session_maker() as db:
                try:
                    # Get the monitor
                    result = await db.execute(
                        select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
                    )
                    monitor = result.scalar_one_or_none()

                    if not monitor or not monitor.enabled:
                        logger.warning(f"Monitor {monitor_id} not found or disabled")
                        return

                    # Check if file is already tracked
                    existing = await db.execute(
                        select(MediaFile).where(MediaFile.source_path == str(file_path))
                    )
                    if existing.scalar_one_or_none():
                        logger.info(f"File already tracked: {file_path}")
                        return

                    # Initialize processor and matcher
                    processor = FileProcessor(db)
                    matcher = FileMatcher(db)

                    # Skip stability check for manual scans (files are already complete)
                    if not skip_stability_check:
                        if not await processor.wait_for_file_stability(file_path):
                            logger.warning(f"File not stable: {file_path}")
                            return

                    # Check if file is supported
                    if not processor.is_supported_file(file_path):
                        logger.info(f"Unsupported file type: {file_path}")
                        return

                    # Try to match against library items
                    match_result = await matcher.match_file(file_path)

                    if match_result.library_item and match_result.confidence >= match_result.library_item.confidence_threshold:
                        # High confidence match - auto process if enabled
                        if match_result.library_item.auto_process:
                            # Create media file record
                            media_file = await matcher.create_media_file_from_match(file_path, match_result)

                            # Process the file
                            await processor.process_media_file(media_file, match_result.library_item)
                            logger.info(f"Auto-processed file: {file_path} -> {match_result.library_item.name}")

                            # Delete source if configured
                            if monitor.delete_after_processing:
                                try:
                                    file_path.unlink()
                                    logger.info(f"Deleted source file: {file_path}")
                                except Exception as e:
                                    logger.error(f"Failed to delete source: {e}")
                        else:
                            # Queue for manual approval
                            await matcher.queue_for_approval(file_path, match_result)
                            logger.info(f"File queued for approval (auto_process disabled): {file_path}")
                    else:
                        # Low confidence or no match - queue for approval
                        await matcher.queue_for_approval(file_path, match_result)
                        logger.info(f"File queued for approval (confidence: {match_result.confidence:.0%}): {file_path}")

                except Exception as e:
                    logger.error(f"Error processing file {file_path}: {e}")

        return callback

    async def start_monitor(self, monitor_id: int) -> bool:
        """Start watching a specific monitor."""
        async with async_session_maker() as db:
            result = await db.execute(
                select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
            )
            monitor = result.scalar_one_or_none()

            if not monitor:
                logger.error(f"Monitor {monitor_id} not found")
                return False

            if not monitor.enabled:
                logger.info(f"Monitor {monitor_id} is disabled, not starting")
                return False

            path = Path(monitor.path)
            if not path.exists():
                logger.error(f"Monitor path does not exist: {path}")
                return False

            callback = await self._create_file_callback(monitor_id)

            success = await self.watcher.start_watching(
                folder_id=monitor_id,
                path=path,
                callback=callback,
                recursive=monitor.recursive,
            )

            if success:
                logger.info(f"Started watching monitor {monitor_id}: {path}")
            return success

    async def stop_monitor(self, monitor_id: int) -> bool:
        """Stop watching a specific monitor."""
        success = await self.watcher.stop_watching(monitor_id)
        if success:
            logger.info(f"Stopped watching monitor {monitor_id}")
        return success

    async def restart_monitor(self, monitor_id: int) -> bool:
        """Restart watching a monitor (e.g., after path change)."""
        await self.stop_monitor(monitor_id)
        return await self.start_monitor(monitor_id)

    async def start_all_monitors(self) -> int:
        """Start all enabled monitors. Returns count of started monitors."""
        async with async_session_maker() as db:
            result = await db.execute(
                select(MonitoredFolder).where(
                    MonitoredFolder.enabled == True,
                )
            )
            monitors = result.scalars().all()

            started = 0
            skipped = 0
            for monitor in monitors:
                # Skip invalid paths
                if not monitor.path or monitor.path.strip() in ("/", "\\"):
                    logger.warning(f"Skipping monitor {monitor.id}: invalid path '{monitor.path}'")
                    skipped += 1
                    continue

                path = Path(monitor.path)
                if not path.exists():
                    logger.warning(f"Skipping monitor {monitor.id}: path does not exist '{monitor.path}'")
                    skipped += 1
                    continue

                if await self.start_monitor(monitor.id):
                    started += 1

            logger.info(f"Started {started} of {len(monitors)} monitors ({skipped} skipped due to invalid paths)")
            return started

    async def scan_monitor(self, monitor_id: int) -> int:
        """Scan a monitor folder for existing files (manual scan, no stability wait)."""
        async with async_session_maker() as db:
            result = await db.execute(
                select(MonitoredFolder).where(MonitoredFolder.id == monitor_id)
            )
            monitor = result.scalar_one_or_none()

            if not monitor:
                return 0

            # Skip stability check for manual scans - files are already complete
            callback = await self._create_file_callback(monitor_id, skip_stability_check=True)

            return await self.watcher.scan_folder(
                path=Path(monitor.path),
                callback=callback,
                recursive=monitor.recursive,
            )

    def is_monitor_active(self, monitor_id: int) -> bool:
        """Check if a monitor is actively being watched."""
        return self.watcher.is_watching(monitor_id)


# Global instance
_manager: ProcessingManager | None = None


def get_processing_manager() -> ProcessingManager:
    """Get the global processing manager instance."""
    global _manager
    if _manager is None:
        _manager = ProcessingManager()
    return _manager
