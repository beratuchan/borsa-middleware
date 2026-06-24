from dataclasses import dataclass, field


@dataclass
class LogRecord:
    timestamp: str
    level: str
    sender_id: str
    transaction_no: str
    message: str
    is_critical: bool = False
    enriched_tags: list = field(default_factory=list)
    processed_at: str = ""
    pipeline_version: str = ""
