from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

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
        client: Optional[GeminiClient] = None,
    ):
        self.llm_config = llm_config
        self.client = client or GeminiClient(
            llm_config.api_key, llm_config.model
        )

    def generate(
        self,
        user_text: str,
        engagement_score: float,
        action_hint: str,
    ) -> ResponseResult:
        if not self.client and not self.client.available:
            return None

        payload = (
            f"User text: {user_text}\n"
            f"Engagement score: {engagement_score}\n"
            f"Suggested tactic: {action_hint}\n"
        )
        raw = self.client.generate_text(
            self.llm_config.system_prompt_path,
            payload,
            temperature=0.4,
        )
        if raw:
            return parse_response_text(raw)
