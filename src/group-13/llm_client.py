from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

import google.generativeai as genai
from google.generativeai.types import HarmBlockThreshold, HarmCategory

logger = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self, api_key: Optional[str], model_name: str):
        if not api_key:
            logger.warning("No API key provided for GeminiClient. LLM calls will fail.")
        else:
            genai.configure(api_key=api_key)

        self.model_name = model_name
        self._system_prompt_cache: dict[str, str] = {}

    def _load_system_prompt(self, path: str) -> str:
        """Loads and caches system prompts to avoid reading disk on every turn."""
        if path in self._system_prompt_cache:
            return self._system_prompt_cache[path]

        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                self._system_prompt_cache[path] = content
                return content
        except FileNotFoundError:
            logger.error(f"System prompt file not found: {path}")
            return ""

    def generate_text(
        self,
        system_prompt_path: str,
        user_payload: str,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> Optional[str]:
        """
        Generates content using Gemini.

        Args:
            system_prompt_path: Path to the system instruction file.
            user_payload: The actual input for the model.
            temperature: Creativity parameter.
            json_mode: If True, forces the model to output valid JSON.
        """
        system_instruction = self._load_system_prompt(system_prompt_path)

        # Initialize model with system instruction
        # Note: We re-init here because system_instruction is set at init time in the Python SDK.
        # This is lightweight.
        generation_config = genai.GenerationConfig(
            temperature=temperature,
            response_mime_type="application/json" if json_mode else "text/plain",
        )

        model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=system_instruction,
        )

        try:
            response = model.generate_content(
                user_payload,
                generation_config=generation_config,
                # Disable safety filters that might block legitimate experiment data
                safety_settings={
                    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
                },
            )
            return response.text
        except Exception as e:
            logger.error(f"Gemini generation failed: {e}")
            return None


def parse_engagement_json(text: str) -> Optional[Dict[str, Any]]:
    try:
        # Clean up potential markdown formatting like ```json ... ```
        cleaned_text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(cleaned_text)
    except json.JSONDecodeError:
        logger.error(f"Failed to decode JSON from LLM response: {text[:100]}...")
        return None
