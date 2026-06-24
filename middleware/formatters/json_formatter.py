import json
from dataclasses import asdict

from formatters.base import FormatStrategy
from models.log_record import LogRecord


class JsonFormatter(FormatStrategy):
    def format(self, log: LogRecord) -> str:
        return json.dumps(asdict(log), ensure_ascii=False, indent=2)

    def assemble(self, fragments: list[str]) -> str:
        return "[" + ",".join(fragments) + "]"

    def content_type(self) -> str:
        return "application/json"
