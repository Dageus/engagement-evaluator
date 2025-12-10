from __future__ import annotations

import argparse
from pathlib import Path

from config import load_app_config
from engagement import EngagementScorer
from llm_client import GeminiClient
from response import ResponseGenerator, parse_response_text
from tts import GTTSClient
from playback import maybe_play


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline harness for engagement+response+TTS.")
    parser.add_argument("--text", required=True, help="User utterance to score and respond to.")
    args = parser.parse_args()

    config = load_app_config([])
    llm_client = GeminiClient(config.llm.api_key, config.llm.response_model)
    scorer = EngagementScorer(config.llm, client=llm_client)
    responder = ResponseGenerator(config.llm, config.conversation, client=llm_client)
    tts = GTTSClient(config.llm)

    engagement = scorer.score_text(args.text)
    response = responder.generate(
        args.text,
        engagement_score=engagement.score,
        action_hint=engagement.action_hint,
    )
    print(f"Score: {engagement.score:.1f}")
    print(f"Rationale: {engagement.rationale}")
    print(f"Action: {response.applied_action}")
    print(f"Reply: {response.reply_text}")

    out_dir = Path("logs") / "harness"
    try:
        out_path = tts.synthesize_to_tempfile(response.reply_text, base_dir=out_dir)
        print(f"TTS saved to: {out_path}")
        maybe_play(str(out_path))
    except Exception as exc:
        print(f"TTS failed: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
