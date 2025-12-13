from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class DialogueState:
    max_history: int = 10
    scores: List[float] = field(default_factory=list)
    tactics: List[str] = field(default_factory=list)

    def record_turn(self, score: Optional[float], tactic: Optional[str]) -> None:
        if score is not None:
            self.scores.append(score)
            self.scores = self.scores[-self.max_history :]
        if tactic:
            self.tactics.append(tactic)
            self.tactics = self.tactics[-self.max_history :]

    def recent_score(self) -> Optional[float]:
        return self.scores[-1] if self.scores else None

    def select_tactic(self, hint: str) -> str:
        if self.scores:
            last = self.scores[-1]
            if last < 30:
                return "re-engage_greeting"
            if last < 60:
                return hint or "follow_up_question"
        return hint or "acknowledge_and_ask"
