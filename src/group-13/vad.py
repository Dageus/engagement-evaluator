from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import numpy as np

from config import AudioConfig

try:  # Optional heavy dependency
    import torch
    from silero_vad import get_speech_timestamps, load_silero_vad
except ImportError:  # pragma: no cover
    torch = None
    get_speech_timestamps = None
    load_silero_vad = None


@dataclass
class SpeechEvent:
    kind: str  # "start" or "end"
    timestamp: float


class VADWrapper:
    """Wrap Silero VAD with a simple energy fallback when unavailable."""

    def __init__(self, config: AudioConfig):
        self.config = config
        self.model = None
        if load_silero_vad:
            try:  # pragma: no cover - runtime loading
                self.model = load_silero_vad()
            except Exception:
                self.model = None
        self._in_speech = False

    def process(self, pcm16: bytes) -> Optional[SpeechEvent]:
        if self.model and get_speech_timestamps and torch:
            tensor = torch.frombuffer(pcm16, dtype=torch.int16).float() / 32768.0
            timestamps = get_speech_timestamps(
                tensor, self.model, sampling_rate=self.config.sample_rate, threshold=0.5
            )
            now = time.time()
            if timestamps and not self._in_speech:
                self._in_speech = True
                return SpeechEvent(kind="start", timestamp=now)
            if not timestamps and self._in_speech:
                self._in_speech = False
                return SpeechEvent(kind="end", timestamp=now)
            return None

        # Fallback: simple energy threshold
        audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32)
        energy = np.abs(audio).mean() if audio.size else 0.0
        threshold = 500.0  # heuristic placeholder
        now = time.time()
        if energy > threshold and not self._in_speech:
            self._in_speech = True
            return SpeechEvent(kind="start", timestamp=now)
        if energy <= threshold and self._in_speech:
            self._in_speech = False
            return SpeechEvent(kind="end", timestamp=now)
        return None
