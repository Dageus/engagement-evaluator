from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from config import LLMConfig
from llm_client import GeminiClient, parse_engagement_json
from prompts import ENGAGEMENT_SYSTEM_PROMPT


@dataclass
class EngagementResult:
    score: float
    rationale: str
    action_hint: str


class EngagementScorer:
    """
    Engagement scorer. Uses Gemini if available; falls back to heuristic logic otherwise.
    """

    def __init__(self, config: LLMConfig, client: Optional[GeminiClient] = None):
        self.config = config
        self.client = client or GeminiClient(config.api_key, config.engagement_model)

    def _heuristic(self, user_text: str, previous_score: Optional[float]) -> EngagementResult:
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
            rationale += f" Previous score: {previous_score}."
        return EngagementResult(score=score, rationale=rationale, action_hint=hint)

    def score_text(self, user_text: str, previous_score: Optional[float] = None) -> EngagementResult:
        if self.client and self.client.available and user_text:
            payload = {
                "latest_user_utterance": user_text,
                "previous_score": previous_score,
            }
            raw = self.client.generate_text(
                ENGAGEMENT_SYSTEM_PROMPT,
                f"Rate engagement for: {payload}",
                temperature=0.1,
            )
            parsed = parse_engagement_json(raw) if raw else None
            if parsed and isinstance(parsed, dict):
                try:
                    return EngagementResult(
                        score=float(parsed.get("score_0_100", 0.0)),
                        rationale=str(parsed.get("rationale", "")),
                        action_hint=str(parsed.get("action_hint", "")),
                    )
                except Exception:
                    pass
        return self._heuristic(user_text, previous_score)
