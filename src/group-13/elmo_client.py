from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

from config import RobotConfig

try:
    from elmo_v2_api.elmo_v2_api import ElmoV2API
except ImportError:  # pragma: no cover - optional dependency for deployment with robot
    ElmoV2API = None

logger = logging.getLogger(__name__)


class RobotUnavailableError(RuntimeError):
    pass


class ElmoClient:
    """
    Light wrapper for ElmoV2API that respects dry-run mode and provides
    basic status/speak/shutdown hooks for the adaptive engagement pipeline.
    """

    def __init__(self, config: RobotConfig):
        self.config = config
        self._api: Optional[Any] = None

    def connect(self) -> None:
        if self.config.dry_run:
            return
        if not self.config.ip:
            raise RobotUnavailableError("Robot IP not provided.")
        if ElmoV2API is None:
            raise RobotUnavailableError(
                "elmo_v2_api package is not installed; install it on the robot control machine."
            )
        self._api = ElmoV2API(self.config.ip, debug=True)

    def status(self) -> Dict[str, Any]:
        if self.config.dry_run:
            return {"status": "dry_run", "ip": self.config.ip}
        if self._api is None:
            raise RobotUnavailableError("Robot not connected.")
        return self._api.status()

    def say_text(self, text: str) -> None:
        if self.config.dry_run:
            return
        if self._api is None:
            raise RobotUnavailableError("Robot not connected.")
        self._api.say(text)

    def shutdown(self) -> None:
        if self.config.dry_run:
            return
        if self._api is None:
            raise RobotUnavailableError("Robot not connected.")
        self._api.shutdown()

    def reboot(self) -> None:
        if self.config.dry_run:
            return
        if self._api is None:
            raise RobotUnavailableError("Robot not connected.")
        self._api.reboot()

    def ensure_connected(self, retries: int = 3, backoff_seconds: float = 2.0) -> None:
        if self.config.dry_run:
            return
        attempt = 0
        while attempt <= retries:
            try:
                self.connect()
                return
            except RobotUnavailableError:
                attempt += 1
                if attempt > retries:
                    raise
                time.sleep(backoff_seconds)

    def close(self) -> None:
        self._api = None

    def __enter__(self) -> "ElmoClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
