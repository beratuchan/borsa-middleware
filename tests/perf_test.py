import json
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

MIDDLEWARE_URL = "http://127.0.0.1:8000"
LOADS = [1_000, 10_000, 100_000]
BATCH_SIZE = 500

_LEVELS = ["CRITICAL", "ERROR", "DEBUG"]


@dataclass
class LoadResult:
    count: int
    seconds: float
    throughput: float
    latency_ms: float


def _make_logs(count: int) -> list[dict]:
    logs = []
    for index in range(count):
        tckn = str(random.randint(1, 9)) + "".join(str(random.randint(0, 9)) for _ in range(10))
        email = f"user{index}@example.com"
        level = _LEVELS[index % len(_LEVELS)]
        logs.append(
            {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "level": level,
                "sender_id": f"SVC-{random.randint(1000, 9999)}",
                "transaction_no": f"TX-{random.randint(1000000, 9999999)}",
                "message": f"Settlement breach for citizen {tckn}, notify {email}",
            }
        )
    return logs


def _post_logs(logs: list[dict]) -> None:
    data = json.dumps(logs).encode("utf-8")
    request = urllib.request.Request(
        f"{MIDDLEWARE_URL}/logs",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        response.read()


def _get_json(path: str) -> dict:
    with urllib.request.urlopen(f"{MIDDLEWARE_URL}{path}", timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _check_health() -> None:
    try:
        status = _get_json("/health")
    except (urllib.error.URLError, TimeoutError) as error:
        raise SystemExit(f"Middleware erisilemez ({MIDDLEWARE_URL}): {error}")
    if status.get("status") != "ok":
        raise SystemExit(f"Middleware saglikli degil: {status}")


def _run_load(count: int) -> LoadResult:
    batches: list[list[dict]] = []
    remaining = count
    while remaining > 0:
        batch_count = min(BATCH_SIZE, remaining)
        batches.append(_make_logs(batch_count))
        remaining -= batch_count

    start = time.perf_counter()
    for batch in batches:
        _post_logs(batch)
    elapsed = time.perf_counter() - start

    throughput = count / elapsed if elapsed > 0 else 0.0
    latency_ms = elapsed / count * 1000 if count > 0 else 0.0
    return LoadResult(count, elapsed, throughput, latency_ms)


def _print_report(results: list[LoadResult], stats: dict) -> None:
    print("=== Performans Testi ===")
    print(f"Middleware: {MIDDLEWARE_URL}")
    print()
    print("| Yuk     | Sure    | Throughput  | Ort. Latency |")
    print("|---------|---------|-------------|--------------|")
    for result in results:
        label = f"{result.count:,}".replace(",", ".")
        print(
            f"| {label:<7} | {result.seconds:>5.2f}s | "
            f"{result.throughput:>8.0f} log/s | {result.latency_ms:>6.2f} ms |"
        )
    print()
    print(
        f"Son stats: total={stats.get('total')}, "
        f"processed={stats.get('processed')}, filtered={stats.get('filtered')}"
    )


def main() -> None:
    _check_health()
    results = [_run_load(load) for load in LOADS]
    stats = _get_json("/stats")
    _print_report(results, stats)


if __name__ == "__main__":
    main()
