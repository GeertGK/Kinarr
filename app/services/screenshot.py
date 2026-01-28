"""Screenshot generation service using FFmpeg."""

import asyncio
import logging
from pathlib import Path

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ScreenshotGenerator:
    """Generates screenshots from video files using FFmpeg."""

    def __init__(
        self,
        positions: list[float] | None = None,
        format: str | None = None,
        quality: int | None = None,
    ):
        self.positions = positions or settings.screenshot_positions_list
        self.format = format or settings.screenshot_format
        self.quality = quality or settings.screenshot_quality

    async def generate_screenshots(
        self,
        video_path: Path,
        duration: int | None = None,
    ) -> list[Path]:
        """Generate screenshots at specified positions.

        Args:
            video_path: Path to the video file
            duration: Video duration in seconds (will be probed if not provided)

        Returns:
            List of paths to generated screenshot files
        """
        if not video_path.exists():
            logger.error(f"Video file not found: {video_path}")
            return []

        # Get duration if not provided
        if duration is None:
            duration = await self._get_duration(video_path)
            if duration is None:
                logger.error(f"Could not determine duration for {video_path}")
                return []

        screenshots: list[Path] = []
        screenshot_dir = video_path.parent

        for i, position in enumerate(self.positions):
            timestamp = int(duration * position)
            output_path = screenshot_dir / f"{video_path.stem}-screenshot-{i + 1}.{self.format}"

            success = await self._extract_frame(video_path, timestamp, output_path)
            if success:
                screenshots.append(output_path)
            else:
                logger.warning(f"Failed to generate screenshot at {timestamp}s for {video_path}")

        return screenshots

    async def _get_duration(self, video_path: Path) -> int | None:
        """Get video duration using ffprobe."""
        try:
            cmd = [
                "ffprobe",
                "-v", "quiet",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                return int(float(stdout.decode().strip()))
            else:
                logger.error(f"ffprobe error: {stderr.decode()}")
                return None

        except Exception as e:
            logger.error(f"Error getting duration for {video_path}: {e}")
            return None

    async def _extract_frame(
        self,
        video_path: Path,
        timestamp: int,
        output_path: Path,
    ) -> bool:
        """Extract a single frame from the video."""
        try:
            # Build ffmpeg command
            cmd = [
                "ffmpeg",
                "-y",  # Overwrite output file
                "-ss", str(timestamp),  # Seek to timestamp
                "-i", str(video_path),  # Input file
                "-vframes", "1",  # Extract one frame
                "-q:v", str(max(1, min(31, 31 - int(self.quality / 3.3)))),  # Quality
                str(output_path),
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                logger.info(f"Generated screenshot: {output_path}")
                return True
            else:
                logger.error(f"ffmpeg error: {stderr.decode()}")
                return False

        except Exception as e:
            logger.error(f"Error extracting frame from {video_path}: {e}")
            return False

    async def generate_thumbnail(
        self,
        video_path: Path,
        output_path: Path | None = None,
        position: float = 0.25,
        width: int = 320,
    ) -> Path | None:
        """Generate a small thumbnail image.

        Args:
            video_path: Path to the video file
            output_path: Output path (defaults to video_name-thumb.jpg)
            position: Position in video (0.0 to 1.0)
            width: Thumbnail width (height auto-calculated)

        Returns:
            Path to generated thumbnail or None on failure
        """
        if output_path is None:
            output_path = video_path.parent / f"{video_path.stem}-thumb.{self.format}"

        duration = await self._get_duration(video_path)
        if duration is None:
            return None

        timestamp = int(duration * position)

        try:
            cmd = [
                "ffmpeg",
                "-y",
                "-ss", str(timestamp),
                "-i", str(video_path),
                "-vframes", "1",
                "-vf", f"scale={width}:-1",
                "-q:v", str(max(1, min(31, 31 - int(self.quality / 3.3)))),
                str(output_path),
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            await process.communicate()

            if process.returncode == 0:
                return output_path
            return None

        except Exception as e:
            logger.error(f"Error generating thumbnail for {video_path}: {e}")
            return None
