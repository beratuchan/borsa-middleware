import csv
import io

from formatters.base import FormatStrategy
from models.log_record import LogRecord


class CsvFormatter(FormatStrategy):
    HEADER: list[str] = [
        "timestamp",
        "level",
        "sender_id",
        "transaction_no",
        "is_critical",
        "enriched_tags",
        "message",
    ]

    def assemble(self, fragments: list[str]) -> str:
        return "\n".join([self._write_row(self.HEADER), *fragments])

    def format(self, log: LogRecord) -> str:
        row = [
            self._sanitize(log.timestamp),
            self._sanitize(log.level),
            self._sanitize(log.sender_id),
            self._sanitize(log.transaction_no),
            str(log.is_critical),
            self._sanitize("|".join(log.enriched_tags)),
            self._sanitize(log.message),
        ]
        return self._write_row(row)

    def content_type(self) -> str:
        return "text/csv; charset=utf-8"

    @staticmethod
    def _sanitize(value: str) -> str:
        if value.startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    @staticmethod
    def _write_row(values: list[str]) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="")
        writer.writerow(values)
        return buffer.getvalue()
