from __future__ import annotations

import logging
import time
from typing import Optional

from elmo_client import ElmoClient
from pydub import AudioSegment

logger = logging.getLogger(__name__)


class RobotAudioPlayer:

    client : Optional[ElmoClient]

    def __init__(self, elmo_client: ElmoClient | None):
        if elmo_client:
            self.client = elmo_client

    def play_and_block(self, file_path: str):
        """
        Converts MP3 to WAV, sends to Elmo, and blocks execution
        until playback is estimated to finish.
        """
        if file_path.endswith(".mp3"):
            wav_path = file_path.replace(".mp3", ".wav")
            logger.info(f"Converting {file_path} to {wav_path}...")

            audio = AudioSegment.from_mp3(file_path)
            audio.export(wav_path, format="wav")

            duration_seconds = len(audio) / 1000.0
        else:
            wav_path = file_path
            audio = AudioSegment.from_wav(file_path)
            duration_seconds = len(audio) / 1000.0

        logger.info(f"Sending audio to Elmo (Duration: {duration_seconds:.2f}s)")
        start_time = time.time()

        if self.client:
            self.client.send_audio(wav_path)
        else:
            print("No Robot Client Available")

        uncertainty_buffer = 0.5
        time.sleep(duration_seconds + uncertainty_buffer)

        logger.info("Playback finished (estimated).")
        return time.time() - start_time
