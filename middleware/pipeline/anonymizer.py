from __future__ import annotations

import re
from typing import Optional

from models.log_record import LogRecord
from pipeline.handler import Handler


class AnonymizeHandler(Handler):
    IBAN_PATTERN: re.Pattern[str] = re.compile(r"\bTR\d{24}\b")
    CARD_PATTERN: re.Pattern[str] = re.compile(r"\b\d{4}[ ]?\d{4}[ ]?\d{4}[ ]?\d{4}\b")
    TCKN_PATTERN: re.Pattern[str] = re.compile(r"\b[1-9]\d{10}\b")
    EMAIL_PATTERN: re.Pattern[str] = re.compile(
        r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
    )
    PHONE_INTL_PATTERN: re.Pattern[str] = re.compile(r"\+90[ ]?5\d{9}\b")
    PHONE_LOCAL_PATTERN: re.Pattern[str] = re.compile(r"\b0[5]\d{9}\b")

    def handle(self, log: LogRecord) -> Optional[LogRecord]:
        log.message = self._anonymize(log.message)
        return self._pass_to_next(log)

    def _anonymize(self, text: str) -> str:
        text = self._mask_iban(text)
        text = self._mask_card(text)
        text = self._mask_tckn(text)
        text = self._mask_email(text)
        text = self._mask_phone(text)
        return text

    def _mask_iban(self, text: str) -> str:
        return self.IBAN_PATTERN.sub(
            lambda match: f"TR** **** **** **** **** **{match.group()[-2:]}", text
        )

    def _mask_card(self, text: str) -> str:
        return self.CARD_PATTERN.sub(self._format_card, text)

    def _mask_tckn(self, text: str) -> str:
        return self.TCKN_PATTERN.sub(
            lambda match: f"*******{match.group()[-4:]}", text
        )

    def _mask_email(self, text: str) -> str:
        return self.EMAIL_PATTERN.sub("***@***.***", text)

    def _mask_phone(self, text: str) -> str:
        text = self.PHONE_INTL_PATTERN.sub(self._format_phone, text)
        text = self.PHONE_LOCAL_PATTERN.sub(self._format_phone, text)
        return text

    @staticmethod
    def _format_card(match: re.Match[str]) -> str:
        digits = re.sub(r"\s", "", match.group())
        return f"**** **** **** {digits[-4:]}"

    @staticmethod
    def _format_phone(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group())
        last4 = digits[-4:]
        return f"+90 5** *** {last4[:2]} {last4[2:]}"
