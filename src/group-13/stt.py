from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import numpy as np

from config import LLMConfig

try:  # Optional dependency
    from faster_whisper import WhisperModel
except ImportError:  # pragma: no cover - optional runtime dependency
    WhisperModel = None


@dataclass
class STTResult:
    text: str
    confidence: Optional[float]
    latency_ms: float


class SpeechToText:
    """Wrap faster-whisper with a safe placeholder when unavailable."""

    def __init__(self, config: LLMConfig):
        self.config = config
        self._model = None
        if WhisperModel:
            try:  # pragma: no cover - heavy runtime load
                self._model = WhisperModel(self.config.stt_model, device="cpu")
            except Exception:
                self._model = None

    def transcribe(self, pcm16: bytes, sample_rate: int) -> STTResult:
        start = time.time()
        text = ""
        confidence = None
        if self._model:
            audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
            segments, info = self._model.transcribe(
                audio,
                language="en",
                temperature=0.0,
                beam_size=1,
                vad_filter=False,
                without_timestamps=True,
            )
            text = " ".join(seg.text.strip() for seg in segments)
            confidence = getattr(info, "language_probability", None)
        latency_ms = (time.time() - start) * 1000
        return STTResult(text=text, confidence=confidence, latency_ms=latency_ms)
