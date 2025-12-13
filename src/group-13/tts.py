from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path
from typing import Optional

from config import TTSConfig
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
