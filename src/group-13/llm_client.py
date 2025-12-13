from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

import google.generativeai as genai

logger = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self, api_key: Optional[str], model: str):
        if api_key and genai:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(model)
        else:
            self.model = None

    @property
    def available(self) -> bool:
        return self.model is not None

    def generate_text(
        self, system_prompt_path: str, user_payload: str, temperature: float = 0.2
    ) -> Optional[str]:
        if not self.available:
            return None
        system_prompt = open(system_prompt_path).read()
        resp = self.model.generate_content(
            [
                {"role": "system", "parts": [system_prompt]},
                {"role": "user", "parts": [user_payload]},
            ],
            generation_config={"temperature": temperature},
        )
        return resp.text


def parse_engagement_json(text: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None
