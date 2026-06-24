from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from models.log_record import LogRecord
from pipeline.handler import Handler


class EnrichHandler(Handler):
    CRITICAL_LEVELS: frozenset[str] = frozenset({"ERROR", "CRITICAL"})
    PIPELINE_VERSION: str = "v1.0"
    TAGS_BY_LEVEL: dict[str, list[str]] = {
        "CRITICAL": ["critical", "high-priority", "needs-immediate-alert"],
        "ERROR": ["error", "needs-attention"],
        "DEBUG": ["debug", "low-priority"],
    }

    def handle(self, log: LogRecord) -> Optional[LogRecord]:
        level = log.level.upper()
        log.is_critical = level in self.CRITICAL_LEVELS
        log.enriched_tags = list(self.TAGS_BY_LEVEL.get(level, [])) + [
            f"sender:{log.sender_id}",
            f"tx:{log.transaction_no}",
        ]
        log.processed_at = datetime.now(timezone.utc).isoformat()
        log.pipeline_version = self.PIPELINE_VERSION
        return self._pass_to_next(log)
