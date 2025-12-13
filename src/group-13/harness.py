from __future__ import annotations

from pathlib import Path

from config import load_app_config
from engagement import EngagementScorer
from llm_client import GeminiClient
from playback import RobotAudioPlayer
from response import ResponseGenerator
from tts import GTTSClient


def main() -> int:
    config = load_app_config()
    llm_client = GeminiClient(config.response_llm.api_key, config.response_llm.model)
    scorer = EngagementScorer(config.engagement_llm, client=llm_client)
    responder = ResponseGenerator(
        config.response_llm, client=llm_client
    )

    player = RobotAudioPlayer()

    tts = GTTSClient(config.response_llm)

    # TODO:
    # This needs to come from the STT
    placeholder_response = ""

    engagement = scorer.score_text(placeholder_response)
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
        # TODO: play audio
        player.play_and_block(out_path)
    except Exception as exc:
        print(f"TTS failed: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
