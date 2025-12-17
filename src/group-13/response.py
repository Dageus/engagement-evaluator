from __future__ import annotations

import logging
from dataclasses import dataclass

from config import LLMConfig
from llm_client import GeminiClient

logger = logging.getLogger(__name__)


@dataclass
class ResponseResult:
    applied_action: str
    reply_text: str


class ResponseGenerator:
    """Response generator: uses Gemini when available."""

    def __init__(self, llm_config: LLMConfig):
        self.llm_config = llm_config
        self.client = GeminiClient(llm_config.api_key, llm_config.model)

    def parse_response_text(self, text: str) -> ResponseResult:
        lines = [line.strip() for line in text.split(";") if line.strip()]
        action = "unspecified"
        reply = ""
        for line in lines:
            if line.lower().startswith("applied action:"):
                parts = line.split(":", 1)
                if len(parts) > 1:
                    action = parts[1].strip()
            elif not reply:
                # Assume first non-action line is the reply
                reply = line

        if not reply:
            reply = "I see. Could you tell me more about that?"

        return ResponseResult(applied_action=action, reply_text=reply)

    def generate(
        self, user_text: str, engagement_score: float, action_hint: str = ""
    ) -> ResponseResult:
        logger.debug("ResponseGenerator: preparing LLM call for reply generation.")
        payload = (
            f"User text: {user_text}\n"
            f"Engagement score: {engagement_score}\n"
            f"Recommended Action: {action_hint}"
        )

        logger.debug(
            "ResponseGenerator: payload for response LLM:\n%s",
            payload,
        )

        # TODO: resolve the path to the SystemPrompts dir
        system_prompt_full_path = self.llm_config.system_prompt_path

        raw = self.client.generate_text(
            system_prompt_full_path,
            payload,
            temperature=0.7,
            json_mode=False,
        )

        if not raw:
            return ResponseResult(
                "error", "I'm having trouble thinking right now. Can you repeat that?"
            )

        result = self.parse_response_text(raw)
        logger.debug(
            "ResponseGenerator: parsed response result: applied_action=%s "
            "reply_text=%s",
            result.applied_action,
            result.reply_text,
        )
        return result
