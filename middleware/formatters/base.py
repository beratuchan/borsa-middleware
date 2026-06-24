from abc import ABC, abstractmethod

from models.log_record import LogRecord


class FormatStrategy(ABC):
    @abstractmethod
    def format(self, log: LogRecord) -> str:
        ...

    @abstractmethod
    def content_type(self) -> str:
        ...

    def assemble(self, fragments: list[str]) -> str:
        return "\n".join(fragments)
