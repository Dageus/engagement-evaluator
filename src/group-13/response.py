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


def parse_response_text(text: str) -> ResponseResult:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    action = "unspecified"
    reply = ""
    for line in lines:
        if line.lower().startswith("applied action:"):
            action = line.split(":", 1)[1].strip() or action
        elif not reply:
            reply = line
    if not reply:
        reply = "Thanks for sharing. Tell me more about that."
    return ResponseResult(applied_action=action, reply_text=reply)


class ResponseGenerator:
    """Response generator: uses Gemini when available; otherwise heuristic replies."""

    def __init__(
        self,
        llm_config: LLMConfig,
    ):
        self.llm_config = llm_config
        self.client = GeminiClient(llm_config.api_key, llm_config.model)

    def generate(
        self,
        user_text: str,
        engagement_score: float,
    ) -> ResponseResult:
        payload = (
            f"User text: {user_text}\n"
            f"Engagement score: {engagement_score}\n"
        )
        raw = self.client.generate_text(
            self.llm_config.system_prompt_path,
            payload,
            temperature=0.4,
        )
        return parse_response_text(raw)
