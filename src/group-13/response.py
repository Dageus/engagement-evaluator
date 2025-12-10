from __future__ import annotations

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from config import ConversationConfig, LLMConfig
from llm_client import GeminiClient
from prompts import RESPONSE_SYSTEM_PROMPT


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

    def __init__(self, llm_config: LLMConfig, convo_config: ConversationConfig, client: Optional[GeminiClient] = None):
        self.llm_config = llm_config
        self.convo_config = convo_config
        self.client = client or GeminiClient(llm_config.api_key, llm_config.response_model)

    def _heuristic(
        self,
        user_text: str,
        engagement_score: float,
        action_hint: str,
        previous_action: Optional[str] = None,
    ) -> ResponseResult:
        if engagement_score < 30:
            action = "light_greeting" if action_hint == "re-engage_greeting" else "warm_prompt"
            reply = "Thanks for sharing. Could you tell me a bit more about that?"
        elif engagement_score < 60:
            action = action_hint or "follow_up_question"
            reply = "That sounds interesting. What made you think about this topic?"
        else:
            action = action_hint or "acknowledge_and_ask"
            reply = "Nice! What else would you like to add on this?"
        if not user_text:
            action = "prompt_speech"
            reply = "I'm ready when you are—feel free to tell me your thoughts."
        formatted = f"Applied action: {action}\n{reply}"
        return parse_response_text(formatted)

    def generate(
        self,
        user_text: str,
        engagement_score: float,
        action_hint: str,
        previous_action: Optional[str] = None,
    ) -> ResponseResult:
        if self.client and self.client.available:
            payload = (
                f"User text: {user_text}\n"
                f"Engagement score: {engagement_score}\n"
                f"Suggested tactic: {action_hint}\n"
                f"Topic: {self.convo_config.topic}"
            )
            raw = self.client.generate_text(
                RESPONSE_SYSTEM_PROMPT,
                payload,
                temperature=0.4,
            )
            if raw:
                return parse_response_text(raw)
        return self._heuristic(user_text, engagement_score, action_hint, previous_action)
