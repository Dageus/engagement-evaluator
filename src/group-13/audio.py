from __future__ import annotations

import queue
import time
from dataclasses import dataclass
from typing import Generator, Optional

from config import AudioConfig

try:  # Optional dependency; falls back to dummy frames when unavailable
    import sounddevice as sd
except ImportError:  # pragma: no cover - optional runtime dependency
    sd = None

HAS_SOUNDDEVICE = sd is not None


@dataclass
class AudioFrame:
    data: bytes
    timestamp: float


class AudioCapture:
    """Non-blocking audio capture yielding ~frame_ms chunks."""

    def __init__(self, config: AudioConfig):
        self.config = config
        self._queue: "queue.Queue[AudioFrame]" = queue.Queue()
        self._stream: Optional[sd.InputStream] = None if sd else None

    def _callback(self, indata, frames, time_info, status):  # pragma: no cover - IO side
        if status:
            # Status info can include underflows/overflows; ignore for now
            pass
        self._queue.put(AudioFrame(data=bytes(indata.tobytes()), timestamp=time.time()))

    def __enter__(self) -> "AudioCapture":
        if sd:
            self._stream = sd.InputStream(
                samplerate=self.config.sample_rate,
                channels=1,
                blocksize=int(self.config.sample_rate * self.config.frame_ms / 1000),
                callback=self._callback,
                dtype="int16",
                device=self.config.mic_device,
            )
            self._stream.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def frames(self) -> Generator[AudioFrame, None, None]:
        """Yield captured audio frames; if sounddevice is unavailable, yield nothing."""
        if not sd:
            return
        while True:
            frame = self._queue.get()
            yield frame
