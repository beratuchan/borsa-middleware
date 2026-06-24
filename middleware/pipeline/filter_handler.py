from __future__ import annotations

from typing import Optional

from models.log_record import LogRecord
from pipeline.handler import Handler


class FilterHandler(Handler):
    DROPPED_LEVELS: frozenset[str] = frozenset({"INFO", "WARNING"})

    def handle(self, log: LogRecord) -> Optional[LogRecord]:
        if log.level.upper() in self.DROPPED_LEVELS:
            return None
        return self._pass_to_next(log)
