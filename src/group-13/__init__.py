from __future__ import annotations

"""
Public interface for the group-13 runtime.

This module re-exports the main session entrypoint so it can be
invoked cleanly from the project root (see `main.py`).
"""

from .session import SessionController, main

__all__ = ["SessionController", "main"]
