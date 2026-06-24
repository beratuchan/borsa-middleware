from html import escape

from formatters.base import FormatStrategy
from models.log_record import LogRecord


class HtmlFormatter(FormatStrategy):
    CRITICAL_LEVELS: frozenset[str] = frozenset({"ERROR", "CRITICAL"})
    HEADERS: list[str] = [
        "Timestamp",
        "Level",
        "Sender",
        "Transaction",
        "Critical",
        "Tags",
        "Message",
    ]

    def header_row(self) -> str:
        cells = "".join(f"<th>{escape(name)}</th>" for name in self.HEADERS)
        return f"<tr>{cells}</tr>"

    def assemble(self, fragments: list[str]) -> str:
        rows = "".join(fragments)
        return (
            "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
            "<title>Borsa Middleware Logs</title></head><body>"
            f"<table border=\"1\">{self.header_row()}{rows}</table>"
            "</body></html>"
        )

    def format(self, log: LogRecord) -> str:
        style = ' style="background:#ffe0e0"' if log.level.upper() in self.CRITICAL_LEVELS else ""
        cells = "".join(
            f"<td>{escape(value)}</td>"
            for value in [
                log.timestamp,
                log.level,
                log.sender_id,
                log.transaction_no,
                str(log.is_critical),
                "|".join(log.enriched_tags),
                log.message,
            ]
        )
        return f"<tr{style}>{cells}</tr>"

    def content_type(self) -> str:
        return "text/html; charset=utf-8"
