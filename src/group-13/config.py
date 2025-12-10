from __future__ import annotations

import argparse
import os
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_STARTER_PROMPT = "Hi, I'm Elmo. What's something you're curious about lately?"
DEFAULT_TOPIC = "Curiosity and daily interests"
DEFAULT_SAMPLE_RATE = 16_000
DEFAULT_FRAME_MS = 30
DEFAULT_MAX_UTTERANCE_SECONDS = 8.0
DEFAULT_SILENCE_TIMEOUT_SECONDS = 1.2
DEFAULT_ENGAGEMENT_MODEL = "gemini-engagement-placeholder"
DEFAULT_RESPONSE_MODEL = "gemini-response-placeholder"
DEFAULT_TTS_MODEL = "gtts"
DEFAULT_TTS_LANGUAGE = "en"
DEFAULT_STT_MODEL = "faster-whisper-small"
DEFAULT_VAD_MODEL = "silero-vad"
DEFAULT_LOG_DIR = Path("logs")
DEFAULT_ROBOT_RECONNECT_SECONDS = 5.0


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


@dataclass
class ConversationConfig:
    starter_prompt: str = DEFAULT_STARTER_PROMPT
    topic: str = DEFAULT_TOPIC


@dataclass
class AudioConfig:
    mic_device: Optional[str] = None
    sample_rate: int = DEFAULT_SAMPLE_RATE
    frame_ms: int = DEFAULT_FRAME_MS
    max_utterance_seconds: float = DEFAULT_MAX_UTTERANCE_SECONDS
    silence_timeout_seconds: float = DEFAULT_SILENCE_TIMEOUT_SECONDS


@dataclass
class LLMConfig:
    engagement_model: str = DEFAULT_ENGAGEMENT_MODEL
    response_model: str = DEFAULT_RESPONSE_MODEL
    api_key: Optional[str] = None
    tts_primary: str = DEFAULT_TTS_MODEL
    tts_language: str = DEFAULT_TTS_LANGUAGE
    stt_model: str = DEFAULT_STT_MODEL
    vad_model: str = DEFAULT_VAD_MODEL


@dataclass
class RobotConfig:
    ip: Optional[str] = None
    protocol: str = "http"
    dry_run: bool = True
    reconnect_seconds: float = DEFAULT_ROBOT_RECONNECT_SECONDS


@dataclass
class LoggingConfig:
    base_dir: Path = DEFAULT_LOG_DIR
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    log_jsonl: bool = True
    log_csv: bool = True


@dataclass
class AppConfig:
    conversation: ConversationConfig
    audio: AudioConfig
    llm: LLMConfig
    robot: RobotConfig
    logging: LoggingConfig

    def to_dict(self) -> Dict[str, Any]:
        return {
            "conversation": asdict(self.conversation),
            "audio": asdict(self.audio),
            "llm": asdict(self.llm),
            "robot": asdict(self.robot),
            "logging": {
                "base_dir": str(self.logging.base_dir),
                "session_id": self.logging.session_id,
                "log_jsonl": self.logging.log_jsonl,
                "log_csv": self.logging.log_csv,
            },
        }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Elmo adaptive engagement prototype")
    parser.add_argument("--starter-prompt", help="Override starter prompt.")
    parser.add_argument("--topic", help="Set the fixed conversation topic.")
    parser.add_argument("--mic-device", help="Input device name or index.")
    parser.add_argument("--sample-rate", type=int, help="Audio sample rate.")
    parser.add_argument("--frame-ms", type=int, help="Audio frame size in milliseconds.")
    parser.add_argument("--max-utterance-seconds", type=float, help="Max speech segment length in seconds.")
    parser.add_argument("--silence-timeout-seconds", type=float, help="Silence timeout to close segments.")
    parser.add_argument("--engagement-model", help="Engagement scoring model id.")
    parser.add_argument("--response-model", help="Response generation model id.")
    parser.add_argument("--stt-model", help="STT model id.")
    parser.add_argument("--vad-model", help="VAD model id.")
    parser.add_argument("--tts-primary", help="Primary TTS model id.")
    parser.add_argument("--tts-language", help="TTS language code (e.g., en, pt).")
    parser.add_argument("--robot-ip", help="Elmo IP/host.")
    parser.add_argument("--robot-protocol", help="Protocol to reach Elmo (http/https).")
    parser.add_argument("--robot-live", action="store_true", help="Attempt live robot connection.")
    parser.add_argument("--session-id", help="Session identifier for logs.")
    parser.add_argument("--log-dir", help="Base directory for session logs.")
    parser.add_argument("--no-jsonl", action="store_true", help="Disable JSONL logging.")
    parser.add_argument("--no-csv", action="store_true", help="Disable CSV logging.")
    return parser


def load_app_config(argv: Optional[list[str]] = None) -> AppConfig:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    conversation = ConversationConfig(
        starter_prompt=args.starter_prompt or os.getenv(
            "STARTER_PROMPT",
            DEFAULT_STARTER_PROMPT,
        ),
        topic=args.topic or os.getenv("CONVERSATION_TOPIC", DEFAULT_TOPIC),
    )

    audio = AudioConfig(
        mic_device=args.mic_device or os.getenv("MIC_DEVICE"),
        sample_rate=args.sample_rate or _env_int("AUDIO_SAMPLE_RATE", DEFAULT_SAMPLE_RATE),
        frame_ms=args.frame_ms or _env_int("AUDIO_FRAME_MS", DEFAULT_FRAME_MS),
        max_utterance_seconds=args.max_utterance_seconds
        or _env_float("AUDIO_MAX_UTTERANCE_SECONDS", DEFAULT_MAX_UTTERANCE_SECONDS),
        silence_timeout_seconds=args.silence_timeout_seconds
        or _env_float("AUDIO_SILENCE_TIMEOUT_SECONDS", DEFAULT_SILENCE_TIMEOUT_SECONDS),
    )

    llm = LLMConfig(
        engagement_model=args.engagement_model or os.getenv(
            "ENGAGEMENT_MODEL",
            DEFAULT_ENGAGEMENT_MODEL,
        ),
        response_model=args.response_model or os.getenv(
            "RESPONSE_MODEL",
            DEFAULT_RESPONSE_MODEL,
        ),
        api_key=os.getenv("GEMINI_API_KEY"),
        tts_primary=args.tts_primary or os.getenv("TTS_PRIMARY", DEFAULT_TTS_MODEL),
        tts_language=args.tts_language or os.getenv("TTS_LANGUAGE", DEFAULT_TTS_LANGUAGE),
        stt_model=args.stt_model or os.getenv("STT_MODEL", DEFAULT_STT_MODEL),
        vad_model=args.vad_model or os.getenv("VAD_MODEL", DEFAULT_VAD_MODEL),
    )

    robot_ip_arg = args.robot_ip or os.getenv("ROBOT_IP")
    robot_live_requested = bool(args.robot_live and robot_ip_arg)
    robot = RobotConfig(
        ip=robot_ip_arg,
        protocol=args.robot_protocol or os.getenv("ROBOT_PROTOCOL", RobotConfig.protocol),
        dry_run=not robot_live_requested,
        reconnect_seconds=_env_float("ROBOT_RECONNECT_SECONDS", DEFAULT_ROBOT_RECONNECT_SECONDS),
    )

    logging = LoggingConfig(
        base_dir=Path(args.log_dir) if args.log_dir else Path(
            os.getenv("LOG_BASE_DIR", DEFAULT_LOG_DIR)
        ),
        session_id=args.session_id or os.getenv("SESSION_ID", uuid.uuid4().hex),
        log_jsonl=not args.no_jsonl,
        log_csv=not args.no_csv,
    )

    return AppConfig(
        conversation=conversation,
        audio=audio,
        llm=llm,
        robot=robot,
        logging=logging,
    )
