from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class DialogueState:
    max_history: int = 10
    scores: List[float] = field(default_factory=list)

    def record_turn(self, score: Optional[float]) -> None:
        if score is not None:
            self.scores.append(score)
            self.scores = self.scores[-self.max_history :]

    def recent_score(self) -> Optional[float]:
        return self.scores[-1] if self.scores else None
