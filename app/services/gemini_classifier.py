"""Gemini AI classifier service for media file classification."""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

import google.generativeai as genai

from app.config import get_settings
from app.database import async_session_maker

logger = logging.getLogger(__name__)


# Gemini pricing per 1M tokens (USD) - Updated Jan 2025
# https://ai.google.dev/pricing
MODEL_PRICING = {
    # Gemini 2.0
    "gemini-2.0-flash": {"input": 0.10, "output": 0.40},
    "gemini-2.0-flash-lite": {"input": 0.075, "output": 0.30},
    "gemini-2.0-pro": {"input": 1.25, "output": 5.00},
    # Gemini 1.5
    "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
    "gemini-1.5-flash-8b": {"input": 0.0375, "output": 0.15},
    "gemini-1.5-pro": {"input": 1.25, "output": 5.00},
    # Gemini 1.0
    "gemini-1.0-pro": {"input": 0.50, "output": 1.50},
    # Default fallback
    "default": {"input": 0.10, "output": 0.40},
}


@dataclass
class ClassificationResult:
    """Result of a Gemini classification."""

    type: Literal["tv_show", "movie"] = "tv_show"
    show_name: str = ""
    season_name: str | None = None
    season_number: int | None = None
    episode_number: int | None = None
    episode_title: str | None = None
    part_number: int | None = None
    tags: list[str] = field(default_factory=list)
    confidence: float = 0.0
    reasoning: str = ""


@dataclass
class BatchClassificationResult:
    """Result of a batch Gemini classification."""

    results: list[ClassificationResult] = field(default_factory=list)
    groups: list[list[int]] = field(default_factory=list)  # Indices of related files


class GeminiClassifier:
    """Classifies media files using Gemini AI."""

    PROMPT_TEMPLATE = """Analyze this media filename and suggest how to organize it for Plex/Jellyfin.

Filename: {filename}

{context_section}

Based on the filename pattern, determine:
1. Is this a TV Show or Movie?
2. What is the show/movie name?
3. For TV: What season and episode number?
4. What tags/genres apply?

Important guidelines:
- For numbered sequences (like "-1", "-2" at the end), treat these as episode numbers
- If a pattern like "show-name-season-info-1.mp4" is detected, extract season info from the name
- Season names should be DESCRIPTIVE and MEANINGFUL - extract the actual subject matter
- Look for creator/artist names that might be the show name

SEASON NAME EXTRACTION:
The season_name should capture what the content is ABOUT, not just "Season 1".
Examples:
- "chris-lord-alge-my-chemical-romance-welcome-to-the-black-parade-2.mp4"
  → show_name: "Chris Lord-Alge" (the creator/host)
  → season_name: "My Chemical Romance - Welcome To The Black Parade" (the subject matter)
  → episode_number: 2

- "cooking-master-italian-pasta-carbonara-1.mp4"
  → show_name: "Cooking Master"
  → season_name: "Italian Pasta Carbonara"
  → episode_number: 1

For tutorials/workshops: The artist/band/subject should be the season_name.
For series: Use the story arc or theme as season_name.
If no meaningful season name can be extracted, use null.

Respond ONLY with valid JSON in this exact format (no markdown, no code blocks):
{{
  "type": "tv_show",
  "show_name": "string",
  "season_name": "string or null (the SUBJECT/TOPIC, not 'Season 1')",
  "season_number": null,
  "episode_number": 1,
  "episode_title": "string or null",
  "part_number": null,
  "tags": ["tag1", "tag2"],
  "confidence": 0.85,
  "reasoning": "explanation of classification"
}}"""

    BATCH_PROMPT_TEMPLATE = """Analyze these media filenames and suggest how to organize them for Plex/Jellyfin.
Also identify which files are related (belong to the same show/season).

Filenames:
{filenames}

{context_section}

For each filename, determine:
1. Is this a TV Show or Movie?
2. What is the show/movie name?
3. For TV: What season and episode number?
4. What tags/genres apply?

SEASON NAME EXTRACTION:
The season_name should capture what the content is ABOUT, not just "Season 1".
Examples:
- "chris-lord-alge-my-chemical-romance-welcome-to-the-black-parade-2.mp4"
  → show_name: "Chris Lord-Alge" (the creator/host)
  → season_name: "My Chemical Romance - Welcome To The Black Parade" (the subject)

For tutorials/workshops: The artist/band/subject should be the season_name.
For series: Use the story arc or theme as season_name.

Also identify groups of related files that should be organized together.

Respond ONLY with valid JSON in this exact format (no markdown, no code blocks):
{{
  "results": [
    {{
      "filename": "original filename",
      "type": "tv_show",
      "show_name": "string",
      "season_name": "string or null (the SUBJECT/TOPIC, not 'Season 1')",
      "season_number": null,
      "episode_number": 1,
      "episode_title": "string or null",
      "part_number": null,
      "tags": ["tag1"],
      "confidence": 0.85,
      "reasoning": "explanation"
    }}
  ],
  "groups": [[0, 1, 2], [3, 4]]
}}

The "groups" array contains arrays of indices that belong together (same show/season)."""

    # Lightweight prompt for grouping only (Pass 1 of two-pass approach)
    GROUP_PROMPT_TEMPLATE = """Analyze these media filenames and identify which files are RELATED and should be organized together.

Look for patterns like:
- Same show/series name
- Same artist/creator
- Sequential numbering (episode 1, 2, 3...)
- Same topic/subject matter
- Similar naming conventions

Filenames:
{filenames}

{context_section}

Group the files by their relationships. Files in the same group should be organized together as the same show/series.

Respond ONLY with valid JSON (no markdown, no code blocks):
{{
  "groups": [
    {{
      "indices": [0, 1, 2],
      "show_name": "Detected Show Name",
      "type": "tv_show",
      "reason": "Brief explanation"
    }},
    {{
      "indices": [3, 4],
      "show_name": "Another Show",
      "type": "movie",
      "reason": "Brief explanation"
    }}
  ],
  "ungrouped": [5, 6]
}}

Rules:
- "indices" = array of file indices (0-based) that belong together
- "ungrouped" = indices of files that don't clearly belong to any group
- A single file can be its own group if it's clearly a standalone movie
- Be generous with grouping - if files MIGHT be related, group them"""

    def __init__(self, api_key_override: str | None = None):
        """Initialize the Gemini classifier.

        Args:
            api_key_override: Optional API key to use instead of settings
        """
        self.settings = get_settings()
        self._api_key = api_key_override or self.settings.gemini_api_key
        self._model = None
        self._model_name = self.settings.gemini_model

    def _get_model(self) -> genai.GenerativeModel:
        """Get or create the Gemini model instance."""
        if self._model is None:
            genai.configure(api_key=self._api_key)
            self._model = genai.GenerativeModel(self._model_name)
        return self._model

    def _get_context_section(self) -> str:
        """Get the context section for the prompt."""
        if self.settings.gemini_context_prompt:
            return f"User context about their media collection:\n{self.settings.gemini_context_prompt}\n"
        return ""

    def _calculate_cost(
        self, input_tokens: int, output_tokens: int, model: str
    ) -> tuple[float, float, float]:
        """Calculate cost based on token usage.

        Returns:
            Tuple of (input_cost, output_cost, total_cost) in USD
        """
        pricing = MODEL_PRICING.get(model, MODEL_PRICING["default"])
        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]
        return input_cost, output_cost, input_cost + output_cost

    async def _log_request(
        self,
        request_type: str,
        input_tokens: int,
        output_tokens: int,
        filename: str | None = None,
        success: bool = True,
        error_message: str | None = None,
    ) -> None:
        """Log an AI request to the database."""
        from app.models import AIRequestLog

        input_cost, output_cost, total_cost = self._calculate_cost(
            input_tokens, output_tokens, self._model_name
        )

        try:
            async with async_session_maker() as db:
                log_entry = AIRequestLog(
                    model=self._model_name,
                    endpoint="generateContent",
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=input_tokens + output_tokens,
                    input_cost=input_cost,
                    output_cost=output_cost,
                    total_cost=total_cost,
                    request_type=request_type,
                    filename=filename,
                    success=1 if success else 0,
                    error_message=error_message,
                )
                db.add(log_entry)
                await db.commit()
        except Exception as e:
            logger.warning(f"Failed to log AI request: {e}")

    @staticmethod
    async def list_available_models(api_key: str) -> list[dict]:
        """List available Gemini models for the given API key.

        Returns:
            List of model info dicts with name, display_name, description
        """
        try:
            genai.configure(api_key=api_key)
            models = []
            for model in genai.list_models():
                # Only include generative models
                if "generateContent" in model.supported_generation_methods:
                    models.append({
                        "name": model.name.replace("models/", ""),
                        "display_name": model.display_name,
                        "description": model.description,
                        "input_token_limit": model.input_token_limit,
                        "output_token_limit": model.output_token_limit,
                    })
            return sorted(models, key=lambda x: x["name"])
        except Exception as e:
            logger.error(f"Failed to list Gemini models: {e}")
            return []

    @staticmethod
    async def get_usage_stats(days: int = 30) -> dict:
        """Get AI usage statistics.

        Args:
            days: Number of days to include in stats

        Returns:
            Dict with usage statistics
        """
        from sqlalchemy import select, func
        from app.models import AIRequestLog

        try:
            async with async_session_maker() as db:
                # Calculate date cutoff
                from datetime import timedelta
                cutoff = datetime.utcnow() - timedelta(days=days)

                # Total stats
                total_result = await db.execute(
                    select(
                        func.count(AIRequestLog.id).label("total_requests"),
                        func.sum(AIRequestLog.total_tokens).label("total_tokens"),
                        func.sum(AIRequestLog.total_cost).label("total_cost"),
                    ).where(AIRequestLog.created_at >= cutoff)
                )
                total_row = total_result.one()

                # Success rate
                success_result = await db.execute(
                    select(func.count(AIRequestLog.id))
                    .where(
                        AIRequestLog.created_at >= cutoff,
                        AIRequestLog.success == 1,
                    )
                )
                success_count = success_result.scalar() or 0

                # By model
                model_result = await db.execute(
                    select(
                        AIRequestLog.model,
                        func.count(AIRequestLog.id).label("requests"),
                        func.sum(AIRequestLog.total_cost).label("cost"),
                    )
                    .where(AIRequestLog.created_at >= cutoff)
                    .group_by(AIRequestLog.model)
                )
                by_model = [
                    {"model": row.model, "requests": row.requests, "cost": float(row.cost or 0)}
                    for row in model_result.all()
                ]

                # Recent requests
                recent_result = await db.execute(
                    select(AIRequestLog)
                    .where(AIRequestLog.created_at >= cutoff)
                    .order_by(AIRequestLog.created_at.desc())
                    .limit(20)
                )
                recent = [
                    {
                        "id": log.id,
                        "model": log.model,
                        "request_type": log.request_type,
                        "filename": log.filename,
                        "tokens": log.total_tokens,
                        "cost": float(log.total_cost),
                        "success": bool(log.success),
                        "created_at": log.created_at.isoformat(),
                    }
                    for log in recent_result.scalars().all()
                ]

                total_requests = total_row.total_requests or 0
                return {
                    "total_requests": total_requests,
                    "total_tokens": total_row.total_tokens or 0,
                    "total_cost": float(total_row.total_cost or 0),
                    "success_rate": (success_count / total_requests * 100) if total_requests > 0 else 100,
                    "by_model": by_model,
                    "recent_requests": recent,
                    "period_days": days,
                }
        except Exception as e:
            logger.error(f"Failed to get AI usage stats: {e}")
            return {
                "total_requests": 0,
                "total_tokens": 0,
                "total_cost": 0,
                "success_rate": 100,
                "by_model": [],
                "recent_requests": [],
                "period_days": days,
            }

    async def classify_file(self, filename: str) -> ClassificationResult:
        """Analyze filename and return classification suggestion.

        Args:
            filename: The filename to classify

        Returns:
            ClassificationResult with suggested organization
        """
        if not self._api_key:
            logger.warning("Gemini API key not configured")
            return ClassificationResult(reasoning="Gemini API key not configured")

        input_tokens = 0
        output_tokens = 0

        try:
            model = self._get_model()
            prompt = self.PROMPT_TEMPLATE.format(
                filename=filename,
                context_section=self._get_context_section(),
            )

            response = await model.generate_content_async(prompt)
            response_text = response.text.strip()

            # Get token counts from response metadata
            if hasattr(response, 'usage_metadata'):
                input_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0)
                output_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0)

            # Clean up response (remove markdown code blocks if present)
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                response_text = "\n".join(lines[1:-1])

            data = json.loads(response_text)

            # Log successful request
            await self._log_request(
                request_type="classify",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=filename,
                success=True,
            )

            return ClassificationResult(
                type=data.get("type", "tv_show"),
                show_name=data.get("show_name", ""),
                season_name=data.get("season_name"),
                season_number=data.get("season_number"),
                episode_number=data.get("episode_number"),
                episode_title=data.get("episode_title"),
                part_number=data.get("part_number"),
                tags=data.get("tags", []),
                confidence=float(data.get("confidence", 0.5)),
                reasoning=data.get("reasoning", ""),
            )

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response: {e}")
            await self._log_request(
                request_type="classify",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=filename,
                success=False,
                error_message=f"JSON parse error: {e}",
            )
            return ClassificationResult(
                confidence=0.0,
                reasoning=f"Failed to parse AI response: {e}",
            )
        except Exception as e:
            logger.error(f"Gemini classification error: {e}")
            await self._log_request(
                request_type="classify",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=filename,
                success=False,
                error_message=str(e),
            )
            return ClassificationResult(
                confidence=0.0,
                reasoning=f"Classification error: {e}",
            )

    async def classify_batch(
        self, filenames: list[str]
    ) -> BatchClassificationResult:
        """Analyze multiple files, detecting related files.

        Groups files that belong together (same show/season).

        Args:
            filenames: List of filenames to classify

        Returns:
            BatchClassificationResult with results and groups
        """
        if not self._api_key:
            logger.warning("Gemini API key not configured")
            return BatchClassificationResult()

        if not filenames:
            return BatchClassificationResult()

        input_tokens = 0
        output_tokens = 0

        try:
            model = self._get_model()
            filenames_str = "\n".join(
                f"{i+1}. {fn}" for i, fn in enumerate(filenames)
            )
            prompt = self.BATCH_PROMPT_TEMPLATE.format(
                filenames=filenames_str,
                context_section=self._get_context_section(),
            )

            response = await model.generate_content_async(prompt)
            response_text = response.text.strip()

            # Get token counts from response metadata
            if hasattr(response, 'usage_metadata'):
                input_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0)
                output_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0)

            # Clean up response
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                response_text = "\n".join(lines[1:-1])

            data = json.loads(response_text)

            results = []
            for item in data.get("results", []):
                results.append(
                    ClassificationResult(
                        type=item.get("type", "tv_show"),
                        show_name=item.get("show_name", ""),
                        season_name=item.get("season_name"),
                        season_number=item.get("season_number"),
                        episode_number=item.get("episode_number"),
                        episode_title=item.get("episode_title"),
                        part_number=item.get("part_number"),
                        tags=item.get("tags", []),
                        confidence=float(item.get("confidence", 0.5)),
                        reasoning=item.get("reasoning", ""),
                    )
                )

            # Log successful batch request
            await self._log_request(
                request_type="batch_classify",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=f"Batch of {len(filenames)} files",
                success=True,
            )

            return BatchClassificationResult(
                results=results,
                groups=data.get("groups", []),
            )

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini batch response: {e}")
            await self._log_request(
                request_type="batch_classify",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=f"Batch of {len(filenames)} files",
                success=False,
                error_message=f"JSON parse error: {e}",
            )
            return BatchClassificationResult()
        except Exception as e:
            logger.error(f"Gemini batch classification error: {e}")
            await self._log_request(
                request_type="batch_classify",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=f"Batch of {len(filenames)} files",
                success=False,
                error_message=str(e),
            )
            return BatchClassificationResult()

    async def group_files(
        self, filenames: list[str]
    ) -> dict:
        """Group related files together (Pass 1 of two-pass approach).

        This is a lightweight operation that only identifies relationships,
        without doing full classification. Can handle large batches efficiently.

        Args:
            filenames: List of filenames to analyze

        Returns:
            Dict with 'groups' (list of group dicts) and 'ungrouped' (list of indices)
        """
        if not self._api_key:
            logger.warning("Gemini API key not configured")
            return {"groups": [], "ungrouped": list(range(len(filenames)))}

        if not filenames:
            return {"groups": [], "ungrouped": []}

        input_tokens = 0
        output_tokens = 0

        try:
            model = self._get_model()
            filenames_str = "\n".join(
                f"{i}. {fn}" for i, fn in enumerate(filenames)
            )
            prompt = self.GROUP_PROMPT_TEMPLATE.format(
                filenames=filenames_str,
                context_section=self._get_context_section(),
            )

            response = await model.generate_content_async(prompt)
            response_text = response.text.strip()

            # Get token counts from response metadata
            if hasattr(response, 'usage_metadata'):
                input_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0)
                output_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0)

            # Clean up response
            if response_text.startswith("```"):
                lines = response_text.split("\n")
                response_text = "\n".join(lines[1:-1])

            data = json.loads(response_text)

            # Log successful request
            await self._log_request(
                request_type="group_files",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=f"Grouping {len(filenames)} files",
                success=True,
            )

            return {
                "groups": data.get("groups", []),
                "ungrouped": data.get("ungrouped", []),
            }

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini grouping response: {e}")
            await self._log_request(
                request_type="group_files",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=f"Grouping {len(filenames)} files",
                success=False,
                error_message=f"JSON parse error: {e}",
            )
            # Fallback: treat all as ungrouped
            return {"groups": [], "ungrouped": list(range(len(filenames)))}
        except Exception as e:
            logger.error(f"Gemini grouping error: {e}")
            await self._log_request(
                request_type="group_files",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                filename=f"Grouping {len(filenames)} files",
                success=False,
                error_message=str(e),
            )
            return {"groups": [], "ungrouped": list(range(len(filenames)))}

    async def classify_batch_two_pass(
        self, filenames: list[str], chunk_size: int = 25, delay_seconds: float = 0.5
    ) -> BatchClassificationResult:
        """Classify files using two-pass approach for better grouping.

        Pass 1: Group all files together (sees full picture)
        Pass 2: Classify each group in detail (chunked for API limits)

        This approach ensures the AI sees ALL files when determining relationships,
        while still being mindful of API rate limits for detailed classification.

        Args:
            filenames: List of filenames to classify
            chunk_size: Max files per detailed classification request
            delay_seconds: Delay between API calls to avoid rate limits

        Returns:
            BatchClassificationResult with results and groups
        """
        import asyncio

        if not self._api_key or not filenames:
            return BatchClassificationResult()

        logger.info(f"Two-pass classification starting for {len(filenames)} files")

        # === PASS 1: Group all files (sees everything) ===
        logger.info("Pass 1: Grouping files...")
        grouping_result = await self.group_files(filenames)

        groups = grouping_result.get("groups", [])
        ungrouped_indices = grouping_result.get("ungrouped", [])

        logger.info(f"Found {len(groups)} groups and {len(ungrouped_indices)} ungrouped files")

        # === PASS 2: Classify each group in detail ===
        logger.info("Pass 2: Classifying groups...")
        all_results: list[ClassificationResult] = [None] * len(filenames)  # type: ignore
        final_groups: list[list[int]] = []

        # Process each identified group
        for group in groups:
            indices = group.get("indices", [])
            if not indices:
                continue

            # Add to final groups
            final_groups.append(indices)

            # Get filenames for this group
            group_filenames = [filenames[i] for i in indices if i < len(filenames)]

            if not group_filenames:
                continue

            # Classify this group (may need chunking if large)
            for chunk_start in range(0, len(group_filenames), chunk_size):
                chunk_filenames = group_filenames[chunk_start:chunk_start + chunk_size]
                chunk_indices = indices[chunk_start:chunk_start + chunk_size]

                # Small delay between API calls
                if chunk_start > 0:
                    await asyncio.sleep(delay_seconds)

                # Classify this chunk
                chunk_result = await self.classify_batch(chunk_filenames)

                # Map results back to original indices
                for j, classification in enumerate(chunk_result.results):
                    if j < len(chunk_indices):
                        original_idx = chunk_indices[j]
                        if original_idx < len(all_results):
                            all_results[original_idx] = classification

            # Delay between groups
            await asyncio.sleep(delay_seconds)

        # Process ungrouped files (classify individually or in small batches)
        if ungrouped_indices:
            logger.info(f"Classifying {len(ungrouped_indices)} ungrouped files...")
            ungrouped_filenames = [filenames[i] for i in ungrouped_indices if i < len(filenames)]

            for chunk_start in range(0, len(ungrouped_filenames), chunk_size):
                chunk_filenames = ungrouped_filenames[chunk_start:chunk_start + chunk_size]
                chunk_indices = ungrouped_indices[chunk_start:chunk_start + chunk_size]

                await asyncio.sleep(delay_seconds)

                chunk_result = await self.classify_batch(chunk_filenames)

                for j, classification in enumerate(chunk_result.results):
                    if j < len(chunk_indices):
                        original_idx = chunk_indices[j]
                        if original_idx < len(all_results):
                            all_results[original_idx] = classification

        # Fill any None results with empty classifications
        for i in range(len(all_results)):
            if all_results[i] is None:
                all_results[i] = ClassificationResult(
                    type="tv_show",
                    show_name="Unknown",
                    confidence=0.0,
                    reasoning="Classification failed",
                )

        logger.info(f"Two-pass classification complete: {len(all_results)} results, {len(final_groups)} groups")

        return BatchClassificationResult(
            results=all_results,
            groups=final_groups,
        )

    async def test_connection(self) -> bool:
        """Test if API key is valid.

        Returns:
            True if connection is successful, False otherwise
        """
        if not self._api_key:
            return False

        try:
            model = self._get_model()
            response = await model.generate_content_async("Say 'OK' if you can read this.")
            return bool(response.text)
        except Exception as e:
            logger.error(f"Gemini connection test failed: {e}")
            return False
