import logging
import time
import soundfile as sf
import sounddevice as sd

logger = logging.getLogger(__name__)

class LocalAudioPlayer:
    """
    Mock player that plays audio through the computer's speakers
    using sounddevice/soundfile (which you already have installed).
    """
    def play_and_block(self, file_path: str) -> float:
        print(f"[LOCAL] Playing {file_path} on local speakers...")
        try:
            data, fs = sf.read(file_path)
            sd.play(data, fs)
            sd.wait() # Block until audio finishes
            return time.time()
        except Exception as e:
            logger.warning(f"[LOCAL] Error playing audio: {e}")
            return time.time()
