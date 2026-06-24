from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from models.log_record import LogRecord


class Handler(ABC):
    def __init__(self) -> None:
        self._next: Optional[Handler] = None

    def set_next(self, handler: Handler) -> Handler:
        self._next = handler
        return handler

    def _pass_to_next(self, log: LogRecord) -> Optional[LogRecord]:
        if self._next:
            return self._next.handle(log)
        return log

    @abstractmethod
    def handle(self, log: LogRecord) -> Optional[LogRecord]:
        ...
