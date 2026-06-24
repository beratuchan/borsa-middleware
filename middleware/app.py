import json
import sys
from dataclasses import asdict
from typing import Any

from flask import Flask, Response, jsonify, request

from formatters.base import FormatStrategy
from formatters.csv_formatter import CsvFormatter
from formatters.html_formatter import HtmlFormatter
from formatters.json_formatter import JsonFormatter
from models import LogRecord
from pipeline.anonymizer import AnonymizeHandler
from pipeline.enricher import EnrichHandler
from pipeline.filter_handler import FilterHandler
from pipeline.handler import Handler

app = Flask(__name__)

_total = 0
_processed = 0
_filtered = 0

_filter = FilterHandler()
_anon = AnonymizeHandler()
_enrich = EnrichHandler()
_filter.set_next(_anon).set_next(_enrich)
_pipeline: Handler = _filter

ROLE_FORMATTER_MAP: dict[str, FormatStrategy] = {
    "sysadmin": HtmlFormatter(),
    "cybersec": CsvFormatter(),
    "webdev": JsonFormatter(),
}
_default_formatter: FormatStrategy = JsonFormatter()


@app.route("/health", methods=["GET"])
def health() -> Any:
    return jsonify({"status": "ok"})


@app.route("/stats", methods=["GET"])
def stats() -> Any:
    return jsonify({"total": _total, "processed": _processed, "filtered": _filtered})


@app.route("/reset", methods=["POST"])
def reset_stats() -> Any:
    global _total, _processed, _filtered
    _total = _processed = _filtered = 0
    return jsonify({"status": "reset"})


@app.route("/logs", methods=["POST"])
def receive_logs() -> Response:
    global _total, _processed, _filtered

    payload = request.get_json(silent=True)
    if not isinstance(payload, list):
        return Response(
            json.dumps({"error": "expected a JSON list of logs"}),
            status=400,
            content_type="application/json",
        )

    formatter = ROLE_FORMATTER_MAP.get(request.headers.get("X-Role", ""), _default_formatter)

    fragments: list[str] = []
    for item in payload:
        record = _parse_record(item)
        if record is None:
            continue

        _total += 1
        result = _pipeline.handle(record)
        if result is None:
            _filtered += 1
        else:
            _processed += 1
            print(json.dumps(asdict(result)), file=sys.stdout, flush=True)
            fragments.append(formatter.format(result))

    body = formatter.assemble(fragments)
    return Response(body, status=200, content_type=formatter.content_type())


def _parse_record(item: dict[str, Any]) -> LogRecord | None:
    try:
        return LogRecord(
            timestamp=item["timestamp"],
            level=item["level"],
            sender_id=item["sender_id"],
            transaction_no=item["transaction_no"],
            message=item["message"],
        )
    except (KeyError, TypeError):
        print(f"Malformed log skipped: {item}", file=sys.stderr, flush=True)
        return None
