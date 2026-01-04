from __future__ import annotations

import logging
import queue
import sys
import time
import numpy as np
from dataclasses import dataclass
from typing import Generator, Optional

import sounddevice as sd
from config import AudioConfig, load_app_config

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

    def clear(self):
        """Discard all currently buffered audio frames."""
        with self._queue.mutex:
            self._queue.queue.clear()

    def __enter__(self) -> "AudioCapture":
        self._stream = sd.InputStream(
            samplerate=self.config.sample_rate,
            channels=1,
            blocksize=int(self.config.sample_rate * self.config.frame_ms / 1000),
            callback=self._callback,
            dtype="int16",
            device=None,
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

if __name__=="__main__":
    config = load_app_config()
    print(f"Opening stream: {config.audio.sample_rate}Hz, {config.audio.frame_ms}ms frames")
    print("Speak into the microphone! (Press Ctrl+C to stop)")

    try:
        with AudioCapture(config.audio) as capture:
            for frame in capture.frames():
                samples = np.frombuffer(frame.data, dtype=np.float32)

                volume = np.sqrt(np.mean(samples**2))

                bar_len = int(volume * 100) 
                bar = "#" * bar_len

                sys.stdout.write(f"\rVolume: |{bar:<50}| {volume:.4f}")
                sys.stdout.flush()

    except KeyboardInterrupt:
        print("\nTest finished.")
