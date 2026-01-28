"""Tests for core services."""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.services.screenshot import ScreenshotGenerator
from app.services.nfo_generator import NFOGenerator
from app.services.matcher import FileMatcher, MatchResult


class TestScreenshotGenerator:
    """Tests for ScreenshotGenerator service."""

    @pytest.mark.asyncio
    async def test_get_duration_failure(self):
        """Test duration extraction handles missing files."""
        generator = ScreenshotGenerator()
        duration = await generator._get_duration(Path("/nonexistent/file.mp4"))
        assert duration is None


class TestNFOGenerator:
    """Tests for NFOGenerator service."""

    @pytest.mark.asyncio
    async def test_generate_episode_nfo(self, tmp_path: Path):
        """Test generating episode NFO file."""
        generator = NFOGenerator()

        video_path = tmp_path / "S01E01.mp4"
        video_path.touch()

        nfo_path = await generator.generate_nfo(
            video_path=video_path,
            title="Pilot",
            show_name="Test Show",
            season_number=1,
            episode_number=1,
        )

        assert nfo_path is not None
        assert nfo_path.exists()
        assert nfo_path.suffix == ".nfo"

        content = nfo_path.read_text()
        assert "<episodedetails>" in content
        assert "<title>Pilot</title>" in content
        assert "<showtitle>Test Show</showtitle>" in content
        assert "<season>1</season>" in content
        assert "<episode>1</episode>" in content

    @pytest.mark.asyncio
    async def test_generate_movie_nfo(self, tmp_path: Path):
        """Test generating movie NFO file."""
        generator = NFOGenerator()

        video_path = tmp_path / "Movie.mp4"
        video_path.touch()

        nfo_path = await generator.generate_nfo(
            video_path=video_path,
            title="Test Movie",
            year=2024,
        )

        assert nfo_path is not None
        assert nfo_path.exists()

        content = nfo_path.read_text()
        assert "<movie>" in content
        assert "<title>Test Movie</title>" in content
        assert "<year>2024</year>" in content


class TestFileMatcher:
    """Tests for FileMatcher service."""

    def test_extract_episode_info_s01e01(self):
        """Test extracting S01E01 format."""
        matcher = FileMatcher(db=AsyncMock())
        info = matcher._extract_episode_info("Show.Name.S01E05.Episode.Title.mp4")

        assert info.get("season") == 1
        assert info.get("episode") == 5

    def test_extract_episode_info_1x01(self):
        """Test extracting 1x01 format."""
        matcher = FileMatcher(db=AsyncMock())
        info = matcher._extract_episode_info("Show.Name.1x12.Episode.mp4")

        assert info.get("season") == 1
        assert info.get("episode") == 12

    def test_extract_year(self):
        """Test extracting year from filename."""
        matcher = FileMatcher(db=AsyncMock())

        info = matcher._extract_episode_info("Movie Title (2024).mp4")
        assert info.get("year") == 2024

        info = matcher._extract_episode_info("Movie.Title.2023.BluRay.mp4")
        assert info.get("year") == 2023
