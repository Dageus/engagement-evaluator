from __future__ import annotations

import sys
import time
import traceback
from typing import Optional

from audio import AudioCapture
from config import AppConfig, load_app_config
from dialogue_state import DialogueState
from elmo_client import ElmoClient, RobotUnavailableError
from engagement import EngagementScorer
from llm_client import GeminiClient
from response import ResponseGenerator
from session_logger import SessionLogger, SessionTurn
from stt import SpeechToText
from tts import GTTSClient
from vad import VADWrapper


def bootstrap_session(config: AppConfig) -> SessionLogger:
    logger = SessionLogger(config.logging)
    logger.log_event(
        "session_started",
        {
            # add more info here
            "robot_live": not config.robot.dry_run,
        },
    )
    return logger


def maybe_connect_robot(config: AppConfig) -> Optional[ElmoClient]:
    if config.robot.dry_run:
        print("Robot connection skipped (dry-run).")
        return None
    client = ElmoClient(config.robot)
    try:
        client.ensure_connected()
        status = client.status()
        print(f"Elmo status: {status}")
    except RobotUnavailableError as exc:
        print(f"Robot unavailable: {exc}")
        return None
    return client


def log_placeholder_turn(logger: SessionLogger, starter_prompt: str) -> None:
    turn = SessionTurn(
        timestamp=time.time(),
        user_text=None,
        stt_confidence=None,
        engagement_score=None,
        engagement_rationale=None,
        tactic="starter_prompt",
        reply_text=starter_prompt,
        vad_latency_ms=None,
        stt_latency_ms=None,
        reply_latency_ms=None,
        notes="Logged starter prompt for session context.",
    )
    logger.log_turn(turn)


def main(argv: Optional[list[str]] = None) -> int:
    config = load_app_config()
    logger = bootstrap_session(config)
    log_placeholder_turn(logger, config.conversation.starter_prompt)
    robot_client = maybe_connect_robot(config)

    vad = VADWrapper(config.audio)
    stt = SpeechToText(config.llm)
    llm_client = GeminiClient(config.llm.api_key, config.llm.response_model)
    scorer = EngagementScorer(config.llm, client=llm_client)
    responder = ResponseGenerator(config.llm, config.conversation, client=llm_client)
    tts_client = GTTSClient(config.llm)
    state = DialogueState()

    print("Starting capture loop (Ctrl+C to exit)...")
    try:
        with AudioCapture(config.audio) as capture:
            speech_buffer = bytearray()
            speech_active = False
            speech_start_time = None
            last_score: Optional[float] = None
            last_audio_time: Optional[float] = None

            def finalize_utterance(end_timestamp: float, note: str) -> None:
                nonlocal \
                    speech_buffer, \
                    speech_active, \
                    speech_start_time, \
                    last_audio_time, \
                    last_score
                user_pcm = bytes(speech_buffer)
                try:
                    stt_result = stt.transcribe(
                        user_pcm, sample_rate=config.audio.sample_rate
                    )
                    engagement = scorer.score_text(
                        stt_result.text, previous_score=last_score
                    )
                    last_score = engagement.score
                    tactic = state.select_tactic(engagement.action_hint)
                    response = responder.generate(
                        stt_result.text,
                        engagement_score=engagement.score,
                        action_hint=tactic,
                    )
                    try:
                        tts_path = tts_client.synthesize_to_tempfile(
                            response.reply_text, base_dir=logger.session_dir / "tts"
                        )
                    except Exception as exc:
                        print(f"TTS failed: {exc}")
                        logger.log_error("tts", exc)
                        tts_path = None
                    turn = SessionTurn(
                        timestamp=end_timestamp,
                        user_text=stt_result.text,
                        stt_confidence=stt_result.confidence,
                        engagement_score=engagement.score,
                        engagement_rationale=engagement.rationale,
                        tactic=tactic,
                        reply_text=response.reply_text,
                        tts_path=str(tts_path) if tts_path else None,
                        vad_latency_ms=None,
                        stt_latency_ms=stt_result.latency_ms,
                        reply_latency_ms=None,
                        notes=note,
                    )
                    logger.log_turn(turn)
                    state.record_turn(engagement.score, tactic)
                    if config.robot.dry_run and tts_path:
                        maybe_play(str(tts_path))
                except Exception as exc:
                    print(f"Error finalizing utterance: {exc}")
                    logger.log_error("finalize_utterance", exc)
                finally:
                    speech_buffer = bytearray()
                    speech_active = False
                    speech_start_time = None
                    last_audio_time = None

            for frame in capture.frames():
                now = time.time()
                event = vad.process(frame.data)
                if event and event.kind == "start":
                    speech_buffer = bytearray()
                    speech_active = True
                    speech_start_time = event.timestamp
                    last_audio_time = event.timestamp
                elif event and event.kind == "end" and speech_active:
                    finalize_utterance(event.timestamp, "VAD end")
                else:
                    if speech_active:
                        speech_buffer.extend(frame.data)
                        last_audio_time = now
                        if (
                            speech_start_time
                            and (now - speech_start_time)
                            >= config.audio.max_utterance_seconds
                        ):
                            finalize_utterance(now, "Forced end: max utterance length")
                            continue
                        if (
                            last_audio_time
                            and (now - last_audio_time)
                            >= config.audio.silence_timeout_seconds
                        ):
                            finalize_utterance(now, "Forced end: silence timeout")
                            continue
    except KeyboardInterrupt:
        print("Session stopped by user.")
    except Exception as exc:
        print("Fatal error in capture loop; see events log.")
        logger.log_error("capture_loop", exc)
        traceback.print_exc()
    finally:
        if robot_client:
            robot_client.close()
    print(f"Session ready. Starter prompt: {config.conversation.starter_prompt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
