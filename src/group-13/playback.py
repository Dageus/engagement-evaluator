from __future__ import annotations

import logging
import time

from elmo_client import ElmoClient
from pydub import AudioSegment

logger = logging.getLogger(__name__)


class RobotAudioPlayer:
    client: ElmoClient

    def __init__(self, elmo_client: ElmoClient):
        if elmo_client:
            self.client = elmo_client
            
    def play_remote_sound(self, sound_name: str):
        """Play a sound already uploaded to the robot by name."""
        logger.info(f"Playing remote sound: {sound_name}")
        self.client.play_sound(sound_name)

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

        robot_wav_path = self.client.upload_sound(wav_path)

        self.client.play_sound(robot_wav_path)

        uncertainty_buffer = 0.5
        time.sleep(duration_seconds + uncertainty_buffer)

        logger.info("Playback finished (estimated).")
        return time.time() - start_time
