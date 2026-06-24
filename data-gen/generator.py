import random
from datetime import datetime, timezone

from faker import Faker


class SensitiveDataFactory:
    def __init__(self, faker: Faker) -> None:
        self._faker = faker
        self._builders = [
            self._tckn,
            self._credit_card,
            self._email,
            self._phone,
            self._iban,
        ]

    def random_values(self, minimum: int = 1, maximum: int = 2) -> list[str]:
        count = random.randint(minimum, maximum)
        return [random.choice(self._builders)() for _ in range(count)]

    def _tckn(self) -> str:
        digits = [random.randint(1, 9)] + [random.randint(0, 9) for _ in range(10)]
        return "".join(str(digit) for digit in digits)

    def _credit_card(self) -> str:
        groups = ["".join(str(random.randint(0, 9)) for _ in range(4)) for _ in range(4)]
        separator = " " if random.random() < 0.5 else ""
        return separator.join(groups)

    def _email(self) -> str:
        return self._faker.email()

    def _phone(self) -> str:
        subscriber = "".join(str(random.randint(0, 9)) for _ in range(7))
        prefix = random.choice(["+90 5", "05"])
        return f"{prefix}{random.randint(0, 9)}{random.randint(0, 9)}{subscriber}"

    def _iban(self) -> str:
        digits = "".join(str(random.randint(0, 9)) for _ in range(24))
        return f"TR{digits}"


class MessageComposer:
    _TEMPLATES = {
        "DEBUG": [
            "Order book snapshot cached for symbol {symbol}",
            "Heartbeat received from matching engine, latency {latency}ms",
            "Session token refreshed for client {secret}",
            "Quote stream tick processed for {symbol}",
        ],
        "INFO": [
            "BUY order filled: {qty} lots of {symbol} at {price} for account {secret}",
            "SELL order placed for {symbol} by user {secret}",
            "Portfolio valuation completed for client {secret}",
            "Deposit of {price} TRY confirmed for account holder {secret}",
        ],
        "WARNING": [
            "Order rejected: insufficient margin for client {secret}",
            "Price deviation detected on {symbol}, throttling quotes",
            "Repeated login attempts for user {secret}",
            "Settlement delay flagged for transaction involving {secret}",
        ],
        "ERROR": [
            "Failed to route order for {symbol}, account {secret} not reachable",
            "Payment gateway timeout while charging card {secret}",
            "Risk check failed for client {secret} on {symbol}",
            "KYC verification error for citizen {secret}",
        ],
        "CRITICAL": [
            "Trading halted on {symbol}, exposure breach for client {secret}",
            "Fraud alert: anomalous transfer from account {secret}",
            "Clearing house connection lost during settlement for {secret}",
            "Data breach suspected, leaked record {secret}",
        ],
    }

    _SYMBOLS = ["AKBNK", "THYAO", "GARAN", "ASELS", "KCHOL", "SISE", "TUPRS", "BIMAS"]

    def __init__(self, faker: Faker, sensitive_factory: SensitiveDataFactory) -> None:
        self._faker = faker
        self._sensitive_factory = sensitive_factory

    def compose(self, level: str) -> str:
        template = random.choice(self._TEMPLATES[level])
        secrets = self._sensitive_factory.random_values()
        message = template.format(
            symbol=random.choice(self._SYMBOLS),
            qty=random.randint(1, 5000),
            price=f"{random.uniform(1.0, 9999.0):.2f}",
            latency=random.randint(1, 250),
            secret=secrets[0],
        )
        if len(secrets) > 1:
            message = f"{message} | ref: {secrets[1]}"
        return message


class LogGenerator:
    _LEVEL_WEIGHTS = {
        "CRITICAL": 0.05,
        "ERROR": 0.10,
        "WARNING": 0.20,
        "INFO": 0.40,
        "DEBUG": 0.25,
    }

    def __init__(self, faker: Faker | None = None) -> None:
        faker = faker or Faker()
        self._composer = MessageComposer(faker, SensitiveDataFactory(faker))
        self._levels = list(self._LEVEL_WEIGHTS.keys())
        self._weights = list(self._LEVEL_WEIGHTS.values())

    def generate(self, count: int) -> list[dict]:
        return [self._build_entry() for _ in range(count)]

    def _build_entry(self) -> dict:
        level = random.choices(self._levels, weights=self._weights, k=1)[0]
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "sender_id": f"SVC-{random.randint(1000, 9999)}",
            "transaction_no": f"TX-{random.randint(1000000, 9999999)}",
            "message": self._composer.compose(level),
        }
