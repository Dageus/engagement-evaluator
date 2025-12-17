from __future__ import annotations

import logging
from dataclasses import dataclass

from config import LLMConfig, load_app_config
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

    def generate(
        self, user_text: str, engagement_score: float, action_hint: str = ""
    ) -> ResponseResult:
        logger.debug("ResponseGenerator: preparing LLM call for reply generation.")

        payload = f'{engagement_score} ; {action_hint} ; "{user_text}"'

        logger.debug(
            "ResponseGenerator: payload for response LLM:\n%s",
            payload,
        )

        system_prompt_full_path = "SystemPrompts/" + self.llm_config.system_prompt_path

        raw = self.client.generate_text(
            system_prompt_full_path,
            payload,
            temperature=0.9,
            json_mode=False,
        )

        if not raw:
            return ResponseResult(
                "error", "I'm having trouble thinking right now. Can you repeat that?"
            )

        reply_text = raw.strip()

        if reply_text.startswith('"') and reply_text.endswith('"'):
            reply_text = reply_text[1:-1]

        logger.debug(
            "ResponseGenerator: generated reply: action=%s text=%s",
            action_hint,
            reply_text,
        )

        return ResponseResult(applied_action=action_hint, reply_text=reply_text)

if __name__ == "__main__":

    config = load_app_config()

    logging.basicConfig(level=logging.DEBUG)

    generator = ResponseGenerator(config.response_llm)

    print("--- TEST 1: High Engagement (Maintain Flow) ---")
    # Expected: Friendly follow-up
    res1 = generator.generate("I love building robots!", engagement_score=5, action_hint="Maintain Flow")
    print(f"Robot: {res1.reply_text}\n")

    print("--- TEST 2: Low Engagement (Implicit Repair) ---")
    # Expected: Joke or Topic Switch
    res2 = generator.generate("I guess.", engagement_score=2, action_hint="Implicit Repair")
    print(f"Robot: {res2.reply_text}\n")

    print("--- TEST 3: Confusion (Explicit Repair) ---")
    # Expected: "I didn't catch that"
    res3 = generator.generate("I'm not interested in talking to you anymore.", engagement_score=1, action_hint="Explicit Repair")
    print(f"Robot: {res3.reply_text}\n")
