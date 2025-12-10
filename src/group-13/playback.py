from __future__ import annotations

from pathlib import Path
from typing import Optional

try:  # Optional dependency
    from playsound import playsound
except ImportError:  # pragma: no cover - optional runtime dependency
    playsound = None


def play_file(path: Path) -> bool:
    if playsound is None:
        return False
    try:
        playsound(str(path), block=True)
        return True
    except Exception:
        return False


def maybe_play(path: Optional[str]) -> bool:
    if not path:
        return False
    return play_file(Path(path))
