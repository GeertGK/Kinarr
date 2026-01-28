"""Helper utility functions."""

import re


def sanitize_filename(name: str) -> str:
    """Sanitize a string for use as a filename.

    Removes or replaces characters that are invalid in filenames
    across different operating systems.
    """
    # Characters invalid on Windows
    invalid_chars = '<>:"/\\|?*'

    # Also remove control characters
    result = "".join(c for c in name if ord(c) >= 32)

    # Replace invalid characters
    for char in invalid_chars:
        result = result.replace(char, "")

    # Remove leading/trailing whitespace and dots
    result = result.strip(". ")

    # Collapse multiple spaces
    result = re.sub(r"\s+", " ", result)

    return result


def format_file_size(size_bytes: int) -> str:
    """Format a file size in bytes to a human-readable string."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 ** 3:
        return f"{size_bytes / (1024 ** 2):.1f} MB"
    else:
        return f"{size_bytes / (1024 ** 3):.2f} GB"


def format_duration(seconds: int | None) -> str:
    """Format a duration in seconds to HH:MM:SS or MM:SS."""
    if seconds is None:
        return "--:--"

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes}:{secs:02d}"


def extract_year_from_string(text: str) -> int | None:
    """Extract a 4-digit year from a string.

    Looks for years in common formats like (2023), .2023., -2023-
    """
    patterns = [
        r"\((\d{4})\)",      # (2023)
        r"\.(\d{4})\.",      # .2023.
        r"[\s_-](\d{4})[\s_-]",  # -2023- or _2023_
        r"^(\d{4})[\s._-]",  # 2023. at start
        r"[\s._-](\d{4})$",  # .2023 at end
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            year = int(match.group(1))
            # Validate it's a reasonable year
            if 1900 <= year <= 2100:
                return year

    return None


def clean_title(text: str) -> str:
    """Clean a title string by removing common artifacts.

    Removes release group tags, quality indicators, etc.
    """
    # Remove common release group patterns
    patterns = [
        r"\[.*?\]",           # [Group]
        r"\(.*?(720p|1080p|2160p|4k|x264|x265|hevc|avc).*?\)",  # Quality in parens
        r"(720p|1080p|2160p|4k|x264|x265|hevc|avc|bluray|webrip|hdtv)",
        r"(proper|repack|rerip)",
        r"[-.]+(www|torrent|yify|yts)[-.\w]*",
    ]

    result = text
    for pattern in patterns:
        result = re.sub(pattern, "", result, flags=re.IGNORECASE)

    # Replace dots and underscores with spaces
    result = re.sub(r"[._]+", " ", result)

    # Clean up multiple spaces
    result = re.sub(r"\s+", " ", result)

    return result.strip()
