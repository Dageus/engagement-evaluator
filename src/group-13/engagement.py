from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from config import LLMConfig
from llm_client import GeminiClient, parse_engagement_json

logger = logging.getLogger(__name__)


@dataclass
class EngagementResult:
    score: float
    rationale: str
    action_hint: str


class EngagementScorer:
    """
    Engagement scorer. Uses Gemini to analyze user text and latency.
    """

    def __init__(self, config: LLMConfig):
        self.config = config
        self.client = GeminiClient(config.api_key, config.model)

    def _heuristic(
        self, user_text: str, previous_score: Optional[float]
    ) -> EngagementResult:
        text = user_text.strip() if user_text else ""
        if not text:
            score = 5.0
            rationale = "No speech detected; treating as disengaged."
            hint = "re-engage_greeting"
        else:
            length = len(text.split())
            score = min(100.0, 40.0 + length * 5.0)
            rationale = f"Heuristic score based on utterance length ({length} words)."
            hint = "follow_up_question" if score < 60 else "acknowledge_and_ask"

        if previous_score is not None:
            rationale += f" (Previous: {previous_score})"

        return EngagementResult(score=score, rationale=rationale, action_hint=hint)

    def score_text(
        self, user_text: str, previous_score: Optional[float] = None
    ) -> EngagementResult:
        if self.client and user_text:
            # Construct a clear payload for the LLM
            logger.debug(
                "EngagementScorer: preparing LLM call for engagement scoring."
            )
            payload = {
                "latest_user_utterance": user_text,
                "previous_engagement_score": previous_score
                if previous_score
                else "N/A",
            }

            logger.debug(
                "EngagementScorer: payload for engagement LLM: %s",
                payload,
            )

            # Use JSON mode for reliable parsing
            raw = self.client.generate_text(
                self.config.system_prompt_path,
                f"Analyze this interaction: {payload}",
                temperature=0.1,  # Low temp for consistent scoring
                json_mode=True,  # FORCE JSON OUTPUT
            )

            parsed = parse_engagement_json(raw) if raw else None

            if parsed and isinstance(parsed, dict):
                try:
                    result = EngagementResult(
                        score=float(parsed.get("score_0_100", 0.0)),
                        rationale=str(parsed.get("rationale", "No rationale provided")),
                        action_hint=str(parsed.get("action_hint", "neutral")),
                    )
                    logger.debug(
                        "EngagementScorer: parsed LLM engagement result: score=%s "
                        "action_hint=%s rationale=%s",
                        result.score,
                        result.action_hint,
                        result.rationale,
                    )
                    return result
                except (ValueError, TypeError) as e:
                    logger.warning(f"Malformed JSON fields from LLM: {e}")
                    pass
            else:
                logger.warning(
                    "LLM returned empty or invalid JSON; falling back to heuristic."
                )

        logger.debug("EngagementScorer: using heuristic engagement scorer.")
        return self._heuristic(user_text, previous_score)
