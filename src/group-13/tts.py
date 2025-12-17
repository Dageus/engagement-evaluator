from __future__ import annotations

import io
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

from config import TTSConfig, load_app_config
from gtts import gTTS

logger = logging.getLogger(__name__)


class TTSClient:
    def __init__(self, config: TTSConfig):
        # HACK: only gTTS is allowed, but let's give the illusion more options are available
        self.model = config.model
        self.language = config.language
        self.slow = False

    def synthesize_bytes(self, text: str) -> bytes:
        buffer = io.BytesIO()
        gTTS(text=text, lang=self.language, slow=self.slow).write_to_fp(buffer)
        return buffer.getvalue()

    def synthesize_to_file(self, text: str, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        gTTS(text=text, lang=self.language, slow=self.slow).save(str(path))
        return path

    def synthesize_to_tempfile(
        self, text: str, base_dir: Optional[Path] = None
    ) -> Path:
        base = base_dir or Path(tempfile.gettempdir())
        base.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3", dir=base) as tmp:
            gTTS(text=text, lang=self.language, slow=self.slow).save(tmp.name)
            return Path(tmp.name)

if __name__ == "__main__":

    # 1. Setup
    print("--- Initializing TTS Client ---")
    # Mock configuration
    config = load_app_config()
    tts = TTSClient(config.tts)

    test_text = "Hello, this is a test of the emergency broadcast system."

    # --- TEST 1: Synthesize to RAM (Bytes) ---
    print("\n[1/3] Testing Memory Synthesis (Bytes)...")
    try:
        audio_data = tts.synthesize_bytes(test_text)
        print(f"Success! Generated {len(audio_data)} bytes.")

        header = audio_data[:3]
        print(f"Header bytes: {header}")
        if len(audio_data) < 100:
            print("WARNING: Audio seems suspiciously small.")
    except Exception as e:
        print(f"FAILED: {e}")

    # --- TEST 2: Synthesize to Specific File ---
    print("\n[2/3] Testing File Synthesis...")
    output_path = Path("test_output.mp3")
    try:
        # Delete if exists from previous run
        if output_path.exists():
            os.remove(output_path)

        saved_path = tts.synthesize_to_file(test_text, output_path)

        if saved_path.exists() and saved_path.stat().st_size > 0:
            print(f"Success! Saved to {saved_path} ({saved_path.stat().st_size} bytes).")
        else:
            print("FAILED: File was not created or is empty.")

    except Exception as e:
        print(f"FAILED: {e}")

    # --- TEST 3: Synthesize to Temp File ---
    print("\n[3/3] Testing Temp File Synthesis...")
    try:
        # Create a local temp dir to see it easily, or use default
        temp_dir = Path("tts_test")

        temp_path = tts.synthesize_to_tempfile(test_text, base_dir=temp_dir)

        if temp_path.exists():
            print(f"Success! Created temp file at: {temp_path}")
            print(f"Size: {temp_path.stat().st_size} bytes")
        else:
            print("FAILED: Temp file not found.")

    except Exception as e:
        print(f"FAILED: {e}")
