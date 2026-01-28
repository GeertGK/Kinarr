"""Core services for Sortarr."""

from app.services.file_processor import FileProcessor
from app.services.watcher import FileWatcher
from app.services.screenshot import ScreenshotGenerator
from app.services.nfo_generator import NFOGenerator
from app.services.matcher import FileMatcher
from app.services.gemini_classifier import GeminiClassifier
from app.services.metadata_images import MetadataImageGenerator

__all__ = [
    "FileProcessor",
    "FileWatcher",
    "ScreenshotGenerator",
    "NFOGenerator",
    "FileMatcher",
    "GeminiClassifier",
    "MetadataImageGenerator",
]
