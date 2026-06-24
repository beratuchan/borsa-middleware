import sys
import time

import requests


class LogSender:
    _MAX_ATTEMPTS = 3
    _RETRY_DELAY_SECONDS = 2

    def __init__(self, middleware_url: str) -> None:
        self._endpoint = f"{middleware_url.rstrip('/')}/logs"

    def send_batch(self, logs: list[dict]) -> bool:
        for attempt in range(1, self._MAX_ATTEMPTS + 1):
            if self._attempt_send(logs, attempt):
                return True
            if attempt < self._MAX_ATTEMPTS:
                time.sleep(self._RETRY_DELAY_SECONDS)
        return False

    def _attempt_send(self, logs: list[dict], attempt: int) -> bool:
        try:
            response = requests.post(self._endpoint, json=logs, timeout=10)
            response.raise_for_status()
            return True
        except requests.RequestException as error:
            self._report_failure(attempt, error)
            return False

    def _report_failure(self, attempt: int, error: Exception) -> None:
        print(
            f"Send failed (attempt {attempt}/{self._MAX_ATTEMPTS}): {error}",
            file=sys.stderr,
        )
