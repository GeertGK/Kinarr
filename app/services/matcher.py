"""File matching service for classifying incoming files."""

import json
import logging
import re
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import LibraryItem, MediaFile
from app.services.gemini_classifier import GeminiClassifier, ClassificationResult

logger = logging.getLogger(__name__)
settings = get_settings()


class MatchResult:
    """Result of a file matching attempt."""

    def __init__(
        self,
        library_item: LibraryItem | None = None,
        confidence: float = 0.0,
        matched_by: str | None = None,
        title: str | None = None,
        episode_number: int | None = None,
        season_number: int | None = None,
        part_number: int | None = None,
        alternatives: list["MatchResult"] | None = None,
        gemini_suggestion: ClassificationResult | None = None,
    ):
        self.library_item = library_item
        self.confidence = confidence
        self.matched_by = matched_by
        self.title = title
        self.episode_number = episode_number
        self.season_number = season_number
        self.part_number = part_number
        self.alternatives = alternatives or []
        self.gemini_suggestion = gemini_suggestion


class FileMatcher:
    """Matches files to library items using regex patterns."""

    # Common patterns for extracting episode info
    EPISODE_PATTERNS = [
        # S01E01, s01e01
        r"[Ss](\d{1,2})[Ee](\d{1,2})",
        # 1x01, 01x01
        r"(\d{1,2})[xX](\d{1,2})",
    ]

    # Part patterns for multi-part content
    PART_PATTERNS = [
        r"[-._](?:part|pt|cd|dvd|disc|disk)[-._]?(\d+)",  # -part1, -cd1
        r"[-._](\d+)$",  # -1, .2 at end of stem
    ]

    def __init__(self, db: AsyncSession):
        self.db = db

    async def match_file(self, file_path: Path) -> MatchResult:
        """Attempt to match a file to a library item using regex patterns.

        Args:
            file_path: Path to the file to match

        Returns:
            MatchResult with the best match and alternatives
        """
        filename = file_path.name
        stem = file_path.stem
        results: list[MatchResult] = []

        # Get all library items with regex patterns
        result = await self.db.execute(
            select(LibraryItem).where(LibraryItem.regex_patterns.isnot(None))
        )
        library_items = result.scalars().all()

        for item in library_items:
            # Parse regex patterns
            patterns = []
            try:
                patterns = json.loads(item.regex_patterns)
            except json.JSONDecodeError:
                continue

            # Try each pattern
            for pattern in patterns:
                try:
                    compiled = re.compile(pattern, re.IGNORECASE)
                    if compiled.search(filename):
                        # Extract episode info
                        content_info = self._extract_content_info(filename)

                        results.append(MatchResult(
                            library_item=item,
                            confidence=0.95,  # High confidence for regex matches
                            matched_by="regex",
                            episode_number=content_info.get("episode"),
                            season_number=content_info.get("season"),
                            part_number=content_info.get("part"),
                            title=content_info.get("title"),
                        ))
                        break  # Found match for this item, move to next item
                except re.error as e:
                    logger.warning(f"Invalid regex pattern for item {item.id}: {pattern} - {e}")
                    continue

        # Sort by confidence and return best match
        results.sort(key=lambda r: r.confidence, reverse=True)

        if results:
            best = results[0]
            best.alternatives = results[1:5]  # Keep top 4 alternatives
            return best

        # No regex match - fall back to Gemini if enabled
        if settings.gemini_enabled and settings.gemini_api_key:
            try:
                gemini = GeminiClassifier()
                classification = await gemini.classify_file(filename)

                if classification.confidence >= 0.5:
                    return MatchResult(
                        library_item=None,  # To be created or assigned by user
                        confidence=classification.confidence,
                        matched_by="gemini",
                        title=classification.episode_title,
                        episode_number=classification.episode_number,
                        season_number=classification.season_number,
                        part_number=classification.part_number,
                        gemini_suggestion=classification,
                    )
            except Exception as e:
                logger.error(f"Gemini classification failed for {filename}: {e}")

        # No match found
        return MatchResult()

    def _extract_content_info(self, filename: str) -> dict:
        """Extract episode number, season number, part number, and title from filename."""
        info = {}
        stem = Path(filename).stem

        # Try S01E01 format first
        for pattern in self.EPISODE_PATTERNS:
            match = re.search(pattern, filename)
            if match:
                groups = match.groups()
                if len(groups) >= 2:
                    info["season"] = int(groups[0])
                    info["episode"] = int(groups[1])

                    # Check for part number after episode
                    part_match = re.search(self.PART_PATTERNS[0], filename, re.IGNORECASE)
                    if part_match:
                        info["part"] = int(part_match.group(1))

                    # Title is usually after the episode number
                    title_start = match.end()
                    remaining = filename[title_start:]
                    # Clean up common separators and part info
                    remaining = re.sub(r"^[\s._-]+", "", remaining)
                    remaining = re.sub(r"[-._](?:part|pt|cd|dvd|disc|disk)[-._]?\d+.*$", "", remaining, flags=re.IGNORECASE)
                    remaining = Path(remaining).stem  # Remove extension
                    if remaining and len(remaining) > 2:
                        info["title"] = remaining.strip()
                    return info

        # Check for part pattern (for multi-part movies or content without episode numbers)
        for pattern in self.PART_PATTERNS:
            match = re.search(pattern, stem, re.IGNORECASE)
            if match:
                info["part"] = int(match.group(1))
                break

        return info

    async def queue_for_approval(
        self,
        file_path: Path,
        match_result: MatchResult,
    ) -> MediaFile:
        """Add a file to the pending queue as a MediaFile."""
        file_stat = file_path.stat()

        # Build suggested match JSON
        suggested_match = None
        if match_result.library_item:
            suggested_match = json.dumps({
                "library_item_id": match_result.library_item.id,
                "library_item_name": match_result.library_item.name,
                "season_number": match_result.season_number,
                "episode_number": match_result.episode_number,
                "part_number": match_result.part_number,
                "title": match_result.title,
            })
        elif match_result.gemini_suggestion:
            # Store Gemini suggestion for files without library item match
            suggested_match = json.dumps({
                "library_item_id": None,
                "library_item_name": None,
                "season_number": match_result.season_number,
                "episode_number": match_result.episode_number,
                "part_number": match_result.part_number,
                "title": match_result.title,
                "gemini_suggestion": asdict(match_result.gemini_suggestion),
            })

        # Serialize alternatives
        alternatives = []
        for alt in match_result.alternatives[:3]:
            alternatives.append({
                "library_item_id": alt.library_item.id if alt.library_item else None,
                "library_item_name": alt.library_item.name if alt.library_item else None,
                "confidence": alt.confidence,
                "reason": alt.matched_by,
            })

        media_file = MediaFile(
            source_path=str(file_path),
            original_filename=file_path.name,
            file_size=file_stat.st_size,
            file_extension=file_path.suffix.lower(),
            library_item_id=match_result.library_item.id if match_result.library_item else None,
            episode_number=match_result.episode_number,
            part_number=match_result.part_number,
            title=match_result.title,
            confidence=match_result.confidence,
            matched_by=match_result.matched_by,
            suggested_match=suggested_match,
            alternatives=json.dumps(alternatives) if alternatives else None,
            status="pending",
        )

        self.db.add(media_file)
        await self.db.commit()
        await self.db.refresh(media_file)

        return media_file

    async def create_media_file_from_match(
        self,
        file_path: Path,
        match_result: MatchResult,
    ) -> MediaFile:
        """Create a MediaFile record for a matched file (for auto-processing)."""
        file_stat = file_path.stat()

        media_file = MediaFile(
            source_path=str(file_path),
            original_filename=file_path.name,
            file_size=file_stat.st_size,
            file_extension=file_path.suffix.lower(),
            library_item_id=match_result.library_item.id if match_result.library_item else None,
            episode_number=match_result.episode_number,
            part_number=match_result.part_number,
            title=match_result.title,
            confidence=match_result.confidence,
            matched_by=match_result.matched_by,
            status="matched",
        )

        self.db.add(media_file)
        await self.db.commit()
        await self.db.refresh(media_file)

        return media_file
