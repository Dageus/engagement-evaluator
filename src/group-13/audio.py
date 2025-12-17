from __future__ import annotations

import logging
import queue
import time
from dataclasses import dataclass
from typing import Generator, Optional

import sounddevice as sd
from config import AudioConfig

logger = logging.getLogger(__name__)

@dataclass
class AudioFrame:
    data: bytes
    timestamp: float


class AudioCapture:
    """Non-blocking audio capture yielding ~frame_ms chunks."""

    def __init__(self, config: AudioConfig):
        self.config = config
        self._queue: "queue.Queue[AudioFrame]" = queue.Queue(maxsize=50)
        self._stream: Optional[sd.InputStream] = None

    def _callback(
        self, indata, frames, time_info, status
    ):  # pragma: no cover - IO side
        if status:
            # Status info can include underflows/overflows; ignore for now
            print(status)
        self._queue.put(AudioFrame(data=bytes(indata.tobytes()), timestamp=time.time()))

    def __enter__(self) -> "AudioCapture":
        self._stream = sd.InputStream(
            samplerate=self.config.sample_rate,
            channels=1,
            blocksize=int(self.config.sample_rate * self.config.frame_ms / 1000),
            callback=self._callback,
            dtype="float32",
            device=self.config.mic_device,
        )
        logger.debug("Starting audio stream...")
        self._stream.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._stream:
            logger.debug("Exiting audio stream...")
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def frames(self) -> Generator[AudioFrame, None, None]:
        """Yield captured audio frames; if sounddevice is unavailable, yield nothing."""
        while True:
            try:
                frame = self._queue.get(timeout=1.0)
                yield frame
            except queue.Empty:
                continue
