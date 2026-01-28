"""Smart filename pattern parser for structured content like tutorials."""

import re
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ParsedFilename:
    """Result of parsing a filename."""
    show_name: str | None = None
    season_name: str | None = None  # Artist + Song or Topic
    episode_number: int = 1
    episode_title: str | None = None
    is_general: bool = False  # True if it's a general topic (Season 00)
    raw_parts: list[str] = field(default_factory=list)
    confidence: float = 0.0


class PatternParser:
    """Parses filenames based on patterns like {engineer}-{artist}-{song}-{episode}.

    Designed for content like Mix With The Masters where:
    - First segment = Engineer/Host (becomes Show)
    - Middle segments = Artist + Song (becomes Season) or Topic (Season 00)
    - Last number = Episode number
    """

    # Known engineers/hosts - helps identify show boundaries
    KNOWN_HOSTS = {
        "chris-lord-alge", "eddie-kramer", "michael-brauer", "jack-joseph-puig",
        "kieron-menzies", "marcella-araica", "andrew-scheps", "tchad-blake",
        "manny-marroquin", "tony-maserati", "steve-albini", "sylvia-massy",
        "bob-clearmountain", "al-schmitt", "tom-elmhirst", "serban-ghenea",
        "stuart-white", "greg-wells", "joe-chiccarelli", "jacquire-king",
    }

    # Single-word topics that indicate general content (Season 00)
    GENERAL_TOPICS = {
        "speakers", "metering", "summing", "monitoring", "headphones",
        "plugins", "eq", "compression", "reverb", "delay", "distortion",
        "mixing", "mastering", "recording", "tracking", "vocals", "drums",
        "bass", "guitars", "keyboards", "automation", "workflow", "setup",
        "assistant", "career", "business", "philosophy", "advice",
    }

    def __init__(self, known_hosts: set[str] | None = None):
        """Initialize parser with optional custom known hosts."""
        self.known_hosts = known_hosts or self.KNOWN_HOSTS

    def parse(self, filename: str) -> ParsedFilename:
        """Parse a filename into show, season, and episode components.

        Args:
            filename: Filename without extension (e.g., "chris-lord-alge-my-chemical-romance-welcome-to-the-black-parade-1")

        Returns:
            ParsedFilename with extracted components
        """
        result = ParsedFilename()

        # Remove file extension if present
        name = re.sub(r'\.[^.]+$', '', filename)

        # Split by dashes
        parts = name.lower().split('-')
        result.raw_parts = parts

        if len(parts) < 2:
            result.confidence = 0.1
            return result

        # Extract episode number from the end
        episode_num = 1
        if parts[-1].isdigit():
            episode_num = int(parts[-1])
            parts = parts[:-1]
        result.episode_number = episode_num

        # Try to identify the show (engineer/host) at the beginning
        show_parts = []
        remaining_parts = parts[:]

        # Check for known multi-word hosts (e.g., "chris-lord-alge")
        for i in range(min(4, len(parts)), 0, -1):
            potential_host = '-'.join(parts[:i])
            if potential_host in self.known_hosts:
                show_parts = parts[:i]
                remaining_parts = parts[i:]
                break

        # If no known host found, try heuristics
        if not show_parts and len(parts) >= 2:
            # Assume first 2-3 parts are the host name
            # Look for patterns like "first-last" or "first-middle-last"
            for i in range(min(3, len(parts)), 0, -1):
                potential = parts[:i]
                # Check if it looks like a name (no numbers, reasonable length)
                if all(p.isalpha() and len(p) > 1 for p in potential):
                    show_parts = potential
                    remaining_parts = parts[i:]
                    break

        if show_parts:
            result.show_name = self._format_name('-'.join(show_parts))
            result.confidence = 0.7

        # Analyze remaining parts for season/episode info
        if remaining_parts:
            # Check if this is general content (single topic)
            if len(remaining_parts) <= 2:
                topic = '-'.join(remaining_parts)
                topic_words = set(remaining_parts)

                # Check if any word matches general topics
                if topic_words & {t.replace('-', '') for t in self.GENERAL_TOPICS}:
                    result.is_general = True
                    result.episode_title = self._format_name(topic)
                    result.season_name = None  # Will use Season 00
                    result.confidence = 0.85
                else:
                    # Short remaining content, might be a topic or short artist name
                    result.episode_title = self._format_name(topic)
                    result.is_general = True
                    result.confidence = 0.6
            else:
                # Longer content - likely "artist-song" format
                # Try to split into artist and song
                season_name = self._extract_artist_song(remaining_parts)
                result.season_name = season_name
                result.is_general = False
                result.confidence = 0.8
        else:
            result.is_general = True
            result.confidence = 0.5

        return result

    def _extract_artist_song(self, parts: list[str]) -> str:
        """Extract artist and song from remaining filename parts.

        Tries to identify natural breaks between artist name and song title.
        """
        if not parts:
            return ""

        # Common words that often appear in song titles
        song_indicators = {'the', 'a', 'an', 'my', 'your', 'our', 'this', 'that'}

        # Look for potential break points
        best_break = len(parts) // 2  # Default to middle

        for i in range(1, len(parts)):
            word = parts[i]
            # Check if this looks like the start of a song title
            if word in song_indicators or (i > 1 and len(word) > 3):
                best_break = i
                break

        # For now, just format the whole thing nicely
        # Artist and song will be combined as the season name
        full_name = self._format_name('-'.join(parts))
        return full_name

    def _format_name(self, dash_name: str) -> str:
        """Convert dash-separated name to Title Case.

        e.g., "chris-lord-alge" -> "Chris Lord Alge"
        e.g., "my-chemical-romance" -> "My Chemical Romance"
        """
        words = dash_name.replace('-', ' ').split()

        # Title case, but keep certain words lowercase (except at start)
        lowercase_words = {'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of'}

        result = []
        for i, word in enumerate(words):
            if i == 0 or word not in lowercase_words:
                result.append(word.capitalize())
            else:
                result.append(word.lower())

        return ' '.join(result)

    def add_known_host(self, host: str) -> None:
        """Add a host to the known hosts list."""
        self.known_hosts.add(host.lower().replace(' ', '-'))

    def parse_batch(self, filenames: list[str]) -> dict[str, list[ParsedFilename]]:
        """Parse multiple filenames and group by show.

        Returns dict of show_name -> list of parsed results.
        """
        results: dict[str, list[ParsedFilename]] = {}

        for filename in filenames:
            parsed = self.parse(filename)
            show = parsed.show_name or "Unknown"

            if show not in results:
                results[show] = []
            results[show].append(parsed)

        return results

    def analyze_collection(self, filenames: list[str]) -> dict:
        """Analyze a collection of filenames to detect patterns.

        Returns analysis including:
        - Detected shows
        - Detected seasons per show
        - Suggested structure
        """
        grouped = self.parse_batch(filenames)

        analysis = {
            "shows": [],
            "total_files": len(filenames),
        }

        for show_name, parsed_files in grouped.items():
            # Group by season
            seasons: dict[str, list[ParsedFilename]] = {}
            general_episodes: list[ParsedFilename] = []

            for pf in parsed_files:
                if pf.is_general:
                    general_episodes.append(pf)
                else:
                    season = pf.season_name or "Unknown"
                    if season not in seasons:
                        seasons[season] = []
                    seasons[season].append(pf)

            show_info = {
                "name": show_name,
                "seasons": [],
                "total_episodes": len(parsed_files),
            }

            # Add Season 00 for general content
            if general_episodes:
                show_info["seasons"].append({
                    "number": 0,
                    "name": "General",
                    "episodes": len(general_episodes),
                    "titles": [ep.episode_title for ep in general_episodes],
                })

            # Add numbered seasons
            for i, (season_name, episodes) in enumerate(sorted(seasons.items()), start=1):
                show_info["seasons"].append({
                    "number": i,
                    "name": season_name,
                    "episodes": len(episodes),
                })

            analysis["shows"].append(show_info)

        return analysis
