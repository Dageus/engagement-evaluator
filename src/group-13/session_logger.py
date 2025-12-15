from __future__ import annotations

import csv
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from config import LoggingConfig


@dataclass
class SessionTurn:
    # --- Context ---
    turn_id: int
    timestamp: float

    # --- Inputs ---
    user_text: Optional[str]
    user_audio_duration: float

    # --- Experimental Metrics (DVs) ---
    user_response_latency: Optional[float]

    # --- System Performance ---
    stt_latency_ms: Optional[float]
    processing_latency_ms: float

    # --- Cognition (The "Blackbox") ---
    engagement_score: float
    engagement_rationale: str

    # --- Experimental Condition (IV) ---
    suggested_strategy: str
    applied_strategy: str

    # --- Outputs ---
    reply_text: str
    tts_path: Optional[str]

    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SessionLogger:
    def __init__(self, config: LoggingConfig):
        self.config = config
        self.session_dir = Path(config.base_dir) / config.session_id
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.csv_path = self.session_dir / "turns.csv"
        self.jsonl_path = self.session_dir / "turns.jsonl"
        if config.log_csv and not self.csv_path.exists():
            self._write_csv_header()

    def _write_csv_header(self) -> None:
        fieldnames = list(SessionTurn.__dataclass_fields__.keys())
        with self.csv_path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

    def log_turn(self, turn: SessionTurn) -> None:
        record = turn.to_dict()
        if self.config.log_csv:
            self._append_csv(record)
        if self.config.log_jsonl:
            self._append_jsonl(record)

    def log_event(self, event: str, payload: Optional[Dict[str, Any]] = None) -> None:
        record = {
            "timestamp": time.time(),
            "event": event,
            "payload": payload or {},
        }
        path = self.session_dir / "events.jsonl"
        with path.open("a") as f:
            f.write(json.dumps(record) + "\n")

    def log_error(self, where: str, error: Exception) -> None:
        self.log_event(
            "error",
            {
                "where": where,
                "type": type(error).__name__,
                "message": str(error),
            },
        )

    def _append_csv(self, record: Dict[str, Any]) -> None:
        fieldnames = list(SessionTurn.__dataclass_fields__.keys())
        with self.csv_path.open("a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writerow(record)

    def _append_jsonl(self, record: Dict[str, Any]) -> None:
        with self.jsonl_path.open("a") as f:
            f.write(json.dumps(record) + "\n")

    def log_many(self, turns: Iterable[SessionTurn]) -> None:
        for turn in turns:
            self.log_turn(turn)
