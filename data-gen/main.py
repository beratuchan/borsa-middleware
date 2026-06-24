import os
import time

from generator import LogGenerator
from sender import LogSender


class Config:
    def __init__(self) -> None:
        self.middleware_url = os.getenv("MIDDLEWARE_URL", "http://middleware:8000")
        self.batch_size = int(os.getenv("BATCH_SIZE", "50"))
        self.total_logs = int(os.getenv("TOTAL_LOGS", "500"))
        self.delay_seconds = int(os.getenv("DELAY_MS", "100")) / 1000


class GenerationRunner:
    def __init__(self, config: Config, generator: LogGenerator, sender: LogSender) -> None:
        self._config = config
        self._generator = generator
        self._sender = sender

    def run(self) -> None:
        sent = 0
        while sent < self._config.total_logs:
            batch_size = min(self._config.batch_size, self._config.total_logs - sent)
            logs = self._generator.generate(batch_size)
            ok = self._sender.send_batch(logs)
            sent += batch_size
            status = "Sent" if ok else "FAILED to send"
            print(f"{status} batch of {batch_size} logs (total: {sent}/{self._config.total_logs})")
            if sent < self._config.total_logs:
                time.sleep(self._config.delay_seconds)


def main() -> None:
    config = Config()
    runner = GenerationRunner(config, LogGenerator(), LogSender(config.middleware_url))
    runner.run()


if __name__ == "__main__":
    main()
