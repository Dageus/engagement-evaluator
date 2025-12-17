from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Optional
import scipy.signal

import numpy as np
import soundfile as sf
from config import STTConfig, load_app_config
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

if __name__=="__main__":
    logging.basicConfig(level=logging.DEBUG)

    config = load_app_config()

    print("--- Initializing Model (this may take a few seconds) ---")
    stt_client = STTClient(config.stt)

    wav_path = "assets/speech_to_text.wav"

    if not os.path.exists(wav_path):
        print(f"ERROR: File not found at {wav_path}")
        print("Please place a 16kHz .wav file there to run this test.")
        exit(1)


    audio_data, sample_rate = sf.read(wav_path)

    print(f"Loaded audio: {len(audio_data)} samples @ {sample_rate}Hz")

    if len(audio_data.shape) > 1 and audio_data.shape[1] > 1:
        print("Detected Stereo. Converting to Mono...")
        # Average the left and right channels to get mono
        audio_data = np.mean(audio_data, axis=1)

    if sample_rate != 16000:
        print(f"Resampling from {sample_rate}Hz to 16000Hz...")

        number_of_samples = round(len(audio_data) * float(16000) / sample_rate)

        audio_data = scipy.signal.resample(audio_data, number_of_samples)

    audio_data = np.clip(audio_data, -1.0, 1.0)

    pcm_data = (audio_data * 32767).astype(np.int16)
    pcm_bytes = pcm_data.tobytes()

    print("\n--- Starting Transcription ---")
    try:
        result = stt_client.transcribe(pcm_bytes)
        
        print("\n" + "="*30)
        print("RESULT:")
        print("="*30)
        print(f"Text:       '{result.text}'")
        print(f"Confidence:  {result.confidence}")
        print(f"Latency:     {result.latency_ms:.2f} ms")
        print("="*30)

    except Exception as e:
        print(f"\nFAILED: {e}")
        import traceback
        traceback.print_exc()

