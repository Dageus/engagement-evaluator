from __future__ import annotations

import logging
import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

import dotenv

logger = logging.getLogger(__name__)

DEFAULT_SAMPLE_RATE = 16_000

DEFAULT_FRAME_MS = 30

DEFAULT_MAX_UTTERANCE_SECONDS = 8.0

DEFAULT_SILENCE_TIMEOUT_SECONDS = 1.2

DEFAULT_ENGAGEMENT_MODEL = "gemini-2.5-flash"
DEFAULT_ENGAGEMENT_SYSTEM_PROMPT_PATH = "SystemPromptEvaluator.txt"

DEFAULT_RESPONSE_MODEL = "gemini-2.5-flash"
DEFAULT_RESPONSE_SYSTEM_PROMPT_PATH = "SystemPromptDialogue.txt"
DEFAULT_CONTROL_SYSTEM_PROMPT_PATH = "SystemPromptControl.txt"

DEFAULT_TTS_MODEL = "gtts"

DEFAULT_STT_MODEL = "small.en"
DEFAULT_STT_DEVICE = "cpu"
DEFAULT_STT_TEMPERATURE = "0.0"

DEFAULT_LANGUAGE = "en"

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


@dataclass
class TTSConfig:
    model: str = DEFAULT_TTS_MODEL
    language: str = DEFAULT_LANGUAGE


@dataclass
class STTConfig:
    model: str = DEFAULT_STT_MODEL
    device: str = DEFAULT_STT_DEVICE
    language: str = DEFAULT_LANGUAGE
    temperature: str = DEFAULT_STT_TEMPERATURE


@dataclass
class AudioConfig:
    sample_rate: int = DEFAULT_SAMPLE_RATE
    frame_ms: int = DEFAULT_FRAME_MS
    max_utterance_seconds: float = DEFAULT_MAX_UTTERANCE_SECONDS
    silence_timeout_seconds: float = DEFAULT_SILENCE_TIMEOUT_SECONDS


@dataclass
class LLMConfig:
    model: str = DEFAULT_RESPONSE_MODEL
    system_prompt_path: str = ""
    api_key: Optional[str] = None


@dataclass
class RobotConfig:
    ip: Optional[str] = None
    protocol: str = "http"
    debug: bool = False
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
    audio: AudioConfig
    engagement_llm: LLMConfig
    response_llm: LLMConfig
    stt: STTConfig
    tts: TTSConfig
    robot: RobotConfig
    logging: LoggingConfig

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audio": asdict(self.audio),
            "response_llm": asdict(self.response_llm),
            "engagement_llm": asdict(self.engagement_llm),
            "tts": asdict(self.tts),
            "stt": asdict(self.stt),
            "robot": asdict(self.robot),
            "logging": {
                "base_dir": str(self.logging.base_dir),
                "session_id": self.logging.session_id,
                "log_jsonl": self.logging.log_jsonl,
                "log_csv": self.logging.log_csv,
            },
        }


def load_app_config() -> AppConfig:

    dotenv.load_dotenv()

    audio = AudioConfig(
        sample_rate=_env_int("AUDIO_SAMPLE_RATE", DEFAULT_SAMPLE_RATE),
        frame_ms=_env_int("AUDIO_FRAME_MS", DEFAULT_FRAME_MS),
        max_utterance_seconds=_env_float(
            "AUDIO_MAX_UTTERANCE_SECONDS", DEFAULT_MAX_UTTERANCE_SECONDS
        ),
        silence_timeout_seconds=_env_float(
            "AUDIO_SILENCE_TIMEOUT_SECONDS", DEFAULT_SILENCE_TIMEOUT_SECONDS
        ),
    )

    response_llm = LLMConfig(
        model=os.getenv(
            "RESPONSE_MODEL",
            DEFAULT_RESPONSE_MODEL,
        ),
        system_prompt_path=DEFAULT_RESPONSE_SYSTEM_PROMPT_PATH if os.getenv("ENVIRONMENT", "ENGAGEMENT") == "ENGAGEMENT" else DEFAULT_CONTROL_SYSTEM_PROMPT_PATH,
        api_key=os.getenv("ENGAGEMENT_API_KEY"),
    )

    engagement_llm = LLMConfig(
        model=os.getenv(
            "RESPONSE_MODEL",
            DEFAULT_RESPONSE_MODEL,
        ),
        system_prompt_path=os.getenv(
            "ENGAGEMENT_SYSTEM_PROMPT_PATH", DEFAULT_ENGAGEMENT_SYSTEM_PROMPT_PATH
        ),
        api_key=os.getenv("DIALOGUE_API_KEY"),
    )

    stt = STTConfig(
        model=os.getenv("STT_MODEL", DEFAULT_STT_MODEL),
        device=os.getenv("STT_DEVICE", DEFAULT_STT_DEVICE),
        language=os.getenv("LANGUAGE", DEFAULT_LANGUAGE),
        temperature=eval(os.getenv("STT_TEMPERATURE", DEFAULT_STT_TEMPERATURE))
    )

    tts = TTSConfig(
        model=os.getenv("TTS_MODEL", DEFAULT_TTS_MODEL),
        language=os.getenv("TTS_LANGUAGE", DEFAULT_LANGUAGE),
    )

    robot_ip_arg = os.getenv("ROBOT_IP")
    robot = RobotConfig(
        ip=robot_ip_arg,
        protocol=os.getenv("ROBOT_PROTOCOL", RobotConfig.protocol),
        dry_run=robot_ip_arg is not None,
        debug=eval(os.getenv("DEBUG", "False")),
        reconnect_seconds=_env_float(
            "ROBOT_RECONNECT_SECONDS", DEFAULT_ROBOT_RECONNECT_SECONDS
        ),
    )

    logging = LoggingConfig(
        base_dir=Path(os.getenv("LOG_BASE_DIR", DEFAULT_LOG_DIR)),
        session_id=os.getenv("SESSION_ID", uuid.uuid4().hex),
    )

    appConfig = AppConfig(
        audio=audio,
        response_llm=response_llm,
        engagement_llm=engagement_llm,
        stt=stt,
        tts=tts,
        robot=robot,
        logging=logging,
    )

    print("Returning App config as ", appConfig.to_dict())
    logger.debug("Returning App config as ", appConfig.to_dict())

    return appConfig
