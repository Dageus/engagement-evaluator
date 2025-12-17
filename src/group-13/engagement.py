from __future__ import annotations

import logging
from dataclasses import dataclass
import os
from typing import Optional

from config import LLMConfig, load_app_config
from llm_client import GeminiClient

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

    def _heuristic(self, user_text: str, previous_score: Optional[int]) -> EngagementResult:
        """Fallback if LLM fails."""
        text = user_text.strip()
        if not text:
            return EngagementResult(1, "Silence (Heuristic)", "Explicit Repair")

        words = len(text.split())
        if words <= 1:
            return EngagementResult(2, "One-word answer (Heuristic)", "Implicit Repair")
        elif words <= 3:
            return EngagementResult(3, "Short answer (Heuristic)", "Implicit Repair")
        else:
            return EngagementResult(4, "Detailed answer (Heuristic)", "Maintain Flow")

    def score_text(
        self, user_text: str, previous_score: Optional[int] = None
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

            raw = self.client.generate_text(
                "SystemPrompts/" + self.config.system_prompt_path,
                f"Input: {payload}",
                temperature=0.1,
                json_mode=False,
            )

            if raw:
                try:
                    parts = raw.strip().split(";")

                    if len(parts) >= 2:
                        score_str = parts[0].strip()
                        strategy_str = parts[1].strip()

                        rationale_str = ""
                        if len(parts) == 3:
                            rationale_str = parts[2].strip() if len(parts) > 2 else "Rationale suppressed by prompt."

                        score = int(score_str)
                        score = max(1, min(5, score))

                        return EngagementResult(
                            score=score,
                            rationale=rationale_str, 
                            action_hint=strategy_str
                        )
                    else:
                        logger.warning(f"LLM output format error. Got: {raw}")
                except ValueError:
                    logger.warning(f"Could not parse score integer from: {raw}")

        logger.debug("EngagementScorer: using heuristic engagement scorer.")
        return self._heuristic(user_text, previous_score)

if __name__ == "__main__":

    config = load_app_config()

    logging.basicConfig(level=logging.DEBUG)

    full_path = "SystemPrompts/" + config.engagement_llm.system_prompt_path
    print(full_path)
    if not os.path.exists(full_path):
        print("ERROR WITH SYSTEM PROMPT")
        exit()

    test_cases = [
        ("Wow, that is so interesting! Tell me more about the robot's sensors.", 5),
        ("I don't know.", 3),
        ("Can you stop talking now? I'm bored.", 1)
    ]

    scorer = EngagementScorer(config=config.engagement_llm)

    print("\n" + "="*50)
    print("ENGAGEMENT SCORER TEST")
    print("="*50)

    for utterance, prev_score in test_cases:
        print(f"\nTESTING UTTERANCE: '{utterance}'")
        print(f"PREVIOUS SCORE: {prev_score}")

        try:
            result = scorer.score_text(utterance, previous_score=prev_score)

            print(f"RESULT SCORE:    {result.score}")
            print(f"ACTION HINT:     {result.action_hint}")
            print(f"RATIONALE:       {result.rationale}")
        except Exception as e:
            print(f"FAILED: {e}")

        print("-" * 30)
