"""File watcher service using watchdog."""

import asyncio
import logging
from pathlib import Path
from typing import Callable, Awaitable

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileMovedEvent

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AsyncFileHandler(FileSystemEventHandler):
    """Handler for file system events that calls async callbacks."""

    def __init__(
        self,
        callback: Callable[[Path], Awaitable[None]],
        loop: asyncio.AbstractEventLoop,
        supported_extensions: list[str] | None = None,
    ):
        self.callback = callback
        self.loop = loop
        self.supported_extensions = (
            supported_extensions or settings.supported_extensions_list
        )

    def _is_supported(self, path: str) -> bool:
        """Check if the file has a supported extension."""
        return Path(path).suffix.lower() in self.supported_extensions

    def on_created(self, event: FileCreatedEvent) -> None:
        """Handle file creation events."""
        if event.is_directory:
            return

        if not self._is_supported(event.src_path):
            return

        logger.info(f"File created: {event.src_path}")
        asyncio.run_coroutine_threadsafe(
            self.callback(Path(event.src_path)),
            self.loop,
        )

    def on_moved(self, event: FileMovedEvent) -> None:
        """Handle file move events (rename or move into watched folder)."""
        if event.is_directory:
            return

        if not self._is_supported(event.dest_path):
            return

        logger.info(f"File moved: {event.dest_path}")
        asyncio.run_coroutine_threadsafe(
            self.callback(Path(event.dest_path)),
            self.loop,
        )


class FileWatcher:
    """Manages file system watchers for monitored folders."""

    def __init__(self):
        self.observers: dict[int, Observer] = {}  # folder_id -> observer
        self.handlers: dict[int, AsyncFileHandler] = {}  # folder_id -> handler

    async def start_watching(
        self,
        folder_id: int,
        path: Path,
        callback: Callable[[Path], Awaitable[None]],
        recursive: bool = True,
    ) -> bool:
        """Start watching a folder for new files."""
        if folder_id in self.observers:
            logger.warning(f"Folder {folder_id} is already being watched")
            return False

        # Reject root path
        if str(path) in ("/", "\\"):
            logger.error(f"Cannot watch root directory: {path}")
            return False

        if not path.exists():
            logger.error(f"Watch path does not exist: {path}. Make sure it is mounted in Docker.")
            return False

        if not path.is_dir():
            logger.error(f"Watch path is not a directory: {path}")
            return False

        try:
            loop = asyncio.get_running_loop()
            handler = AsyncFileHandler(callback, loop)
            observer = Observer()
            observer.schedule(handler, str(path), recursive=recursive)
            observer.start()

            self.observers[folder_id] = observer
            self.handlers[folder_id] = handler

            logger.info(f"Started watching folder {folder_id}: {path}")
            return True

        except Exception as e:
            logger.error(f"Error starting watcher for {path}: {e}")
            return False

    async def stop_watching(self, folder_id: int) -> bool:
        """Stop watching a folder."""
        if folder_id not in self.observers:
            return False

        try:
            observer = self.observers[folder_id]
            observer.stop()
            observer.join(timeout=5)

            del self.observers[folder_id]
            del self.handlers[folder_id]

            logger.info(f"Stopped watching folder {folder_id}")
            return True

        except Exception as e:
            logger.error(f"Error stopping watcher for folder {folder_id}: {e}")
            return False

    async def stop_all(self) -> None:
        """Stop all watchers."""
        for folder_id in list(self.observers.keys()):
            await self.stop_watching(folder_id)

    def is_watching(self, folder_id: int) -> bool:
        """Check if a folder is being watched."""
        return folder_id in self.observers

    async def scan_folder(
        self,
        path: Path,
        callback: Callable[[Path], Awaitable[None]],
        recursive: bool = True,
    ) -> int:
        """Scan a folder for existing files and process them."""
        if not path.exists():
            logger.error(f"Scan path does not exist: {path}")
            return 0

        supported_extensions = settings.supported_extensions_list
        count = 0

        if recursive:
            files = path.rglob("*")
        else:
            files = path.glob("*")

        for file_path in files:
            if file_path.is_file() and file_path.suffix.lower() in supported_extensions:
                await callback(file_path)
                count += 1

        logger.info(f"Scanned {count} files in {path}")
        return count


# Global watcher instance
_watcher: FileWatcher | None = None


def get_watcher() -> FileWatcher:
    """Get the global file watcher instance."""
    global _watcher
    if _watcher is None:
        _watcher = FileWatcher()
    return _watcher
