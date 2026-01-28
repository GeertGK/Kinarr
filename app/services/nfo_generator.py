"""NFO file generator for Kodi/Plex/Jellyfin compatibility."""

import logging
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.dom import minidom

logger = logging.getLogger(__name__)


class NFOGenerator:
    """Generates NFO metadata files in Kodi-compatible format."""

    async def generate_nfo(
        self,
        video_path: Path,
        title: str,
        show_name: str | None = None,
        season_number: int | None = None,
        episode_number: int | None = None,
        year: int | None = None,
        plot: str | None = None,
        runtime: int | None = None,
        genres: list[str] | None = None,
        actors: list[str] | None = None,
        director: str | None = None,
        studio: str | None = None,
        rating: float | None = None,
        aired: str | None = None,
    ) -> Path | None:
        """Generate an NFO file for a video.

        Args:
            video_path: Path to the video file
            title: Title of the episode/movie
            show_name: Name of the show (for TV episodes)
            season_number: Season number (for TV episodes)
            episode_number: Episode number (for TV episodes)
            year: Release year
            plot: Plot description
            runtime: Runtime in minutes
            genres: List of genre names
            actors: List of actor names
            director: Director name
            studio: Studio name
            rating: Rating (0-10)
            aired: Air date (YYYY-MM-DD format)

        Returns:
            Path to generated NFO file or None on failure
        """
        try:
            # Determine NFO type and create root element
            if show_name and episode_number is not None:
                root = ET.Element("episodedetails")
                is_episode = True
            else:
                root = ET.Element("movie")
                is_episode = False

            # Add common elements
            self._add_element(root, "title", title)

            if show_name:
                self._add_element(root, "showtitle", show_name)

            if season_number is not None:
                self._add_element(root, "season", str(season_number))

            if episode_number is not None:
                self._add_element(root, "episode", str(episode_number))

            if year:
                self._add_element(root, "year", str(year))

            if plot:
                self._add_element(root, "plot", plot)

            if runtime:
                self._add_element(root, "runtime", str(runtime))

            if rating is not None:
                self._add_element(root, "rating", f"{rating:.1f}")

            if aired:
                self._add_element(root, "aired", aired)

            if studio:
                self._add_element(root, "studio", studio)

            if director:
                self._add_element(root, "director", director)

            # Add genres
            if genres:
                for genre in genres:
                    self._add_element(root, "genre", genre)

            # Add actors
            if actors:
                for actor in actors:
                    actor_elem = ET.SubElement(root, "actor")
                    self._add_element(actor_elem, "name", actor)

            # Add file info
            fileinfo = ET.SubElement(root, "fileinfo")
            streamdetails = ET.SubElement(fileinfo, "streamdetails")
            video = ET.SubElement(streamdetails, "video")
            self._add_element(video, "codec", video_path.suffix.lstrip(".").upper())

            # Add dateadded
            self._add_element(
                root, "dateadded",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )

            # Write NFO file
            nfo_path = video_path.with_suffix(".nfo")
            xml_string = self._prettify(root)

            with open(nfo_path, "w", encoding="utf-8") as f:
                f.write(xml_string)

            logger.info(f"Generated NFO file: {nfo_path}")
            return nfo_path

        except Exception as e:
            logger.error(f"Error generating NFO for {video_path}: {e}")
            return None

    async def generate_season_nfo(
        self,
        season_path: Path,
        season_number: int,
        title: str | None = None,
        plot: str | None = None,
    ) -> Path | None:
        """Generate a season.nfo file for a TV show season folder.

        This follows Jellyfin's NFO format for seasons.
        See: https://jellyfin.org/docs/general/server/metadata/nfo

        Args:
            season_path: Path to the season folder
            season_number: The season number
            title: Season title (e.g., "My Chemical Romance - Welcome To The Black Parade")
            plot: Optional plot/description for the season

        Returns:
            Path to generated NFO file or None on failure
        """
        try:
            root = ET.Element("season")

            # Season title - use descriptive title if available, otherwise default
            if title:
                self._add_element(root, "title", title)
            else:
                self._add_element(root, "title", f"Season {season_number}")

            # Optional plot/description
            if plot:
                self._add_element(root, "plot", plot)

            # Season number
            self._add_element(root, "seasonnumber", str(season_number))

            nfo_path = season_path / "season.nfo"
            xml_string = self._prettify(root)

            with open(nfo_path, "w", encoding="utf-8") as f:
                f.write(xml_string)

            logger.info(f"Generated season NFO file: {nfo_path}")
            return nfo_path

        except Exception as e:
            logger.error(f"Error generating season NFO for {season_path}: {e}")
            return None

    async def generate_show_nfo(
        self,
        show_path: Path,
        title: str,
        year: int | None = None,
        plot: str | None = None,
        genres: list[str] | None = None,
        studio: str | None = None,
        rating: float | None = None,
        premiered: str | None = None,
    ) -> Path | None:
        """Generate a tvshow.nfo file for a TV show folder.

        Args:
            show_path: Path to the show folder
            title: Show title
            year: Premiere year
            plot: Show description
            genres: List of genre names
            studio: Studio/Network name
            rating: Show rating
            premiered: Premiere date (YYYY-MM-DD)

        Returns:
            Path to generated NFO file or None on failure
        """
        try:
            root = ET.Element("tvshow")

            self._add_element(root, "title", title)

            if year:
                self._add_element(root, "year", str(year))

            if plot:
                self._add_element(root, "plot", plot)

            if rating is not None:
                self._add_element(root, "rating", f"{rating:.1f}")

            if premiered:
                self._add_element(root, "premiered", premiered)

            if studio:
                self._add_element(root, "studio", studio)

            if genres:
                for genre in genres:
                    self._add_element(root, "genre", genre)

            self._add_element(
                root, "dateadded",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )

            nfo_path = show_path / "tvshow.nfo"
            xml_string = self._prettify(root)

            with open(nfo_path, "w", encoding="utf-8") as f:
                f.write(xml_string)

            logger.info(f"Generated show NFO file: {nfo_path}")
            return nfo_path

        except Exception as e:
            logger.error(f"Error generating show NFO for {show_path}: {e}")
            return None

    def _add_element(
        self,
        parent: ET.Element,
        tag: str,
        text: str | None = None,
    ) -> ET.Element:
        """Add a child element to a parent."""
        elem = ET.SubElement(parent, tag)
        if text is not None:
            elem.text = text
        return elem

    def _prettify(self, elem: ET.Element) -> str:
        """Return a pretty-printed XML string."""
        rough_string = ET.tostring(elem, encoding="unicode")
        reparsed = minidom.parseString(rough_string)
        return reparsed.toprettyxml(indent="  ", encoding=None)
