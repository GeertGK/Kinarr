"""Metadata image generator service for Jellyfin-compatible artwork."""

import asyncio
import logging
import random
from pathlib import Path
from typing import Literal

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# Image dimensions based on Jellyfin recommendations
IMAGE_SIZES = {
    "cover": (600, 900),      # 2:3 aspect ratio for posters
    "backdrop": (1920, 1080),  # 16:9 for backdrops
    "thumb": (320, 180),      # Thumbnail 16:9
    "banner": (1000, 185),    # Banner for series
}


class MetadataImageGenerator:
    """Generates metadata images for Jellyfin media organization.

    Images are extracted as screenshots from video files instead of placeholders.
    """

    async def _get_video_duration(self, video_path: Path) -> int | None:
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
            return None

        except Exception as e:
            logger.error(f"Error getting duration for {video_path}: {e}")
            return None

    async def _extract_frame(
        self,
        video_path: Path,
        output_path: Path,
        timestamp: int,
        width: int | None = None,
        height: int | None = None,
    ) -> bool:
        """Extract a single frame from video at given timestamp.

        Args:
            video_path: Source video file
            output_path: Output image path
            timestamp: Time in seconds to extract frame
            width: Target width (optional, maintains aspect ratio if only width given)
            height: Target height (optional)

        Returns:
            True if successful, False otherwise
        """
        try:
            # Build scale filter
            if width and height:
                scale_filter = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
            elif width:
                scale_filter = f"scale={width}:-1"
            else:
                scale_filter = None

            cmd = [
                "ffmpeg",
                "-y",
                "-ss", str(timestamp),
                "-i", str(video_path),
                "-vframes", "1",
            ]

            if scale_filter:
                cmd.extend(["-vf", scale_filter])

            # Set quality based on output format
            ext = output_path.suffix.lower()
            if ext in [".jpg", ".jpeg"]:
                cmd.extend(["-q:v", "3"])  # High quality JPEG
            elif ext == ".webp":
                cmd.extend(["-quality", "85"])
            elif ext == ".png":
                cmd.extend(["-compression_level", "6"])

            cmd.append(str(output_path))

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            await process.communicate()

            if process.returncode == 0 and output_path.exists():
                return True
            return False

        except Exception as e:
            logger.error(f"Error extracting frame from {video_path}: {e}")
            return False

    def _find_video_files(self, folder: Path) -> list[Path]:
        """Find all video files in a folder (recursively)."""
        video_extensions = settings.supported_extensions_list
        videos = []

        for ext in video_extensions:
            videos.extend(folder.rglob(f"*{ext}"))

        return videos

    async def _extract_random_frame_from_folder(
        self,
        folder: Path,
        output_path: Path,
        width: int | None = None,
        height: int | None = None,
    ) -> bool:
        """Extract a frame from a random video in the folder.

        Picks a random video and a random timestamp (25-75% of duration).
        """
        videos = self._find_video_files(folder)
        if not videos:
            logger.warning(f"No video files found in {folder}")
            return False

        # Shuffle and try videos until one works
        random.shuffle(videos)

        for video_path in videos[:5]:  # Try up to 5 videos
            duration = await self._get_video_duration(video_path)
            if not duration or duration < 10:
                continue

            # Pick random timestamp between 25% and 75% of duration
            min_ts = int(duration * 0.25)
            max_ts = int(duration * 0.75)
            timestamp = random.randint(min_ts, max_ts)

            success = await self._extract_frame(
                video_path, output_path, timestamp, width, height
            )
            if success:
                logger.info(f"Generated {output_path.name} from {video_path.name}")
                return True

        return False

    async def generate_show_images(
        self,
        show_path: Path,
        show_name: str,
        year: int | None = None,
    ) -> dict[str, Path]:
        """Generate all images for a TV show folder.

        Creates from video screenshots:
        - cover.jpg (poster - cropped to 2:3)
        - backdrop.webp (background - 16:9)
        - thumbnail.jpg (thumb)

        Args:
            show_path: Path to the show folder
            show_name: Name of the show
            year: Optional year for subtitle

        Returns:
            Dict of image type to path
        """
        show_path.mkdir(parents=True, exist_ok=True)
        generated: dict[str, Path] = {}

        # Cover/Poster (2:3 aspect ratio)
        cover_path = show_path / "cover.jpg"
        if not cover_path.exists():
            success = await self._extract_random_frame_from_folder(
                show_path, cover_path,
                width=IMAGE_SIZES["cover"][0],
                height=IMAGE_SIZES["cover"][1],
            )
            if success:
                generated["cover"] = cover_path

        # Backdrop (16:9 aspect ratio)
        backdrop_path = show_path / "backdrop.webp"
        if not backdrop_path.exists():
            success = await self._extract_random_frame_from_folder(
                show_path, backdrop_path,
                width=IMAGE_SIZES["backdrop"][0],
                height=IMAGE_SIZES["backdrop"][1],
            )
            if success:
                generated["backdrop"] = backdrop_path

        # Thumbnail
        thumb_path = show_path / "thumbnail.jpg"
        if not thumb_path.exists():
            success = await self._extract_random_frame_from_folder(
                show_path, thumb_path,
                width=IMAGE_SIZES["thumb"][0],
            )
            if success:
                generated["thumbnail"] = thumb_path

        return generated

    async def generate_season_images(
        self,
        season_path: Path,
        show_name: str,
        season_number: int,
        season_name: str | None = None,
    ) -> dict[str, Path]:
        """Generate all images for a season folder.

        Creates from video screenshots:
        - cover.jpg (season poster - cropped to 2:3)
        - backdrop.webp (background - 16:9)

        Args:
            season_path: Path to the season folder
            show_name: Name of the show
            season_number: Season number
            season_name: Optional custom season name

        Returns:
            Dict of image type to path
        """
        season_path.mkdir(parents=True, exist_ok=True)
        generated: dict[str, Path] = {}

        # Cover
        cover_path = season_path / "cover.jpg"
        if not cover_path.exists():
            success = await self._extract_random_frame_from_folder(
                season_path, cover_path,
                width=IMAGE_SIZES["cover"][0],
                height=IMAGE_SIZES["cover"][1],
            )
            if success:
                generated["cover"] = cover_path

        # Backdrop
        backdrop_path = season_path / "backdrop.webp"
        if not backdrop_path.exists():
            success = await self._extract_random_frame_from_folder(
                season_path, backdrop_path,
                width=IMAGE_SIZES["backdrop"][0],
                height=IMAGE_SIZES["backdrop"][1],
            )
            if success:
                generated["backdrop"] = backdrop_path

        return generated

    async def generate_movie_images(
        self,
        movie_path: Path,
        movie_name: str,
        year: int | None = None,
    ) -> dict[str, Path]:
        """Generate all images for a movie folder.

        Creates from video screenshots:
        - cover.jpg (poster - cropped to 2:3)
        - backdrop.webp (background - 16:9)

        Args:
            movie_path: Path to the movie folder
            movie_name: Name of the movie
            year: Optional year

        Returns:
            Dict of image type to path
        """
        movie_path.mkdir(parents=True, exist_ok=True)
        generated: dict[str, Path] = {}

        # Cover
        cover_path = movie_path / "cover.jpg"
        if not cover_path.exists():
            success = await self._extract_random_frame_from_folder(
                movie_path, cover_path,
                width=IMAGE_SIZES["cover"][0],
                height=IMAGE_SIZES["cover"][1],
            )
            if success:
                generated["cover"] = cover_path

        # Backdrop
        backdrop_path = movie_path / "backdrop.webp"
        if not backdrop_path.exists():
            success = await self._extract_random_frame_from_folder(
                movie_path, backdrop_path,
                width=IMAGE_SIZES["backdrop"][0],
                height=IMAGE_SIZES["backdrop"][1],
            )
            if success:
                generated["backdrop"] = backdrop_path

        return generated

    async def generate_episode_thumbnail(
        self,
        video_path: Path,
        position: float = 0.25,
    ) -> Path | None:
        """Generate episode thumbnail from video.

        Creates: {filename}-thumb.jpg

        Args:
            video_path: Path to the video file
            position: Position in video (0.0 to 1.0)

        Returns:
            Path to generated thumbnail or None on failure
        """
        output_path = video_path.parent / f"{video_path.stem}-thumb.jpg"

        if output_path.exists():
            return output_path

        duration = await self._get_video_duration(video_path)
        if duration is None:
            return None

        timestamp = int(duration * position)

        success = await self._extract_frame(
            video_path, output_path, timestamp,
            width=IMAGE_SIZES["thumb"][0],
        )

        if success:
            logger.info(f"Generated episode thumbnail: {output_path}")
            return output_path
        return None

    async def generate_all_for_library_item(
        self,
        library_item_path: Path,
        name: str,
        item_type: Literal["movie", "tv_show"],
        year: int | None = None,
        seasons: list[tuple[Path, int, str | None]] | None = None,
    ) -> dict[str, dict[str, Path]]:
        """Generate all metadata images for a library item.

        Args:
            library_item_path: Path to the library item folder
            name: Name of the item
            item_type: 'movie' or 'tv_show'
            year: Optional year
            seasons: For TV shows, list of (season_path, season_number, season_name)

        Returns:
            Nested dict of level -> image type -> path
        """
        results: dict[str, dict[str, Path]] = {}

        if item_type == "movie":
            results["movie"] = await self.generate_movie_images(
                library_item_path,
                name,
                year,
            )
        else:
            # TV Show
            results["show"] = await self.generate_show_images(
                library_item_path,
                name,
                year,
            )

            # Generate season images
            if seasons:
                for season_path, season_number, season_name in seasons:
                    key = f"season_{season_number:02d}"
                    results[key] = await self.generate_season_images(
                        season_path,
                        name,
                        season_number,
                        season_name,
                    )

        return results
