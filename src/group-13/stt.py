from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

import numpy as np
from config import STTConfig
from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)


@dataclass
class STTResult:
    text: str
    confidence: Optional[float]
    latency_ms: float


class STTClient:
    """Wrap faster-whisper with a safe placeholder when unavailable."""

    def __init__(self, stt: STTConfig):
        self.language = stt.language
        self.stt_model = stt.model
        self.temperature = stt.temperature
        self._model = WhisperModel(self.stt_model, device=stt.device)

    def transcribe(self, pcm16: bytes) -> STTResult:
        start = time.time()
        text = ""
        confidence = None

        audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0

        segments, info = self._model.transcribe(
            audio,
            language=self.language,
            temperature=0.0,
            beam_size=1,
            vad_filter=False,
            without_timestamps=True,
        )

        text = " ".join(seg.text.strip() for seg in segments)
        confidence = getattr(info, "language_probability", None)
        latency_ms = (time.time() - start) * 1000
        logger.debug(
            "STT: transcription complete: text=%r confidence=%s latency_ms=%.1f",
            text,
            confidence,
            latency_ms,
        )
        return STTResult(text=text, confidence=confidence, latency_ms=latency_ms)
