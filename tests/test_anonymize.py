import json
import re
import subprocess
import sys
import time
import urllib.request
import urllib.error

MIDDLEWARE_URL = "http://127.0.0.1:8000"


def _find_container() -> str:
    result = subprocess.run(
        ["docker", "ps", "--filter", "name=middleware", "--format", "{{.Names}}"],
        capture_output=True, text=True,
    )
    names = [n for n in result.stdout.strip().splitlines() if "middleware" in n]
    if not names:
        print("HATA: middleware container bulunamadi. 'docker ps' ile kontrol edin.")
        sys.exit(1)
    return names[0]

SENSITIVE_PATTERNS = {
    "TCKN":          re.compile(r"\b[1-9]\d{10}\b"),
    "Kredi karti":   re.compile(r"\b\d{4}[ ]?\d{4}[ ]?\d{4}[ ]?\d{4}\b"),
    "E-posta":       re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    "Telefon intl":  re.compile(r"\+90[ ]?5\d{9}\b"),
    "Telefon local": re.compile(r"\b05\d{9}\b"),
    "IBAN":          re.compile(r"\bTR\d{24}\b"),
}

TEST_CASES = [
    ("TCKN",          "ERROR",    "TCKN tespiti: 12345678901 hesap sahibi"),
    ("Kredi karti",   "ERROR",    "Kart: 4532015112830366 onaylandi"),
    ("Kredi karti",   "ERROR",    "Kart bosluklu: 4532 0151 1283 0366 onaylandi"),
    ("E-posta",       "CRITICAL", "E-posta: test.user@example.com sistemden calindi"),
    ("Telefon intl",  "ERROR",    "Telefon intl: +90 5331234567 arama yapildi"),
    ("Telefon local", "ERROR",    "Telefon local: 05331234567 kayit edildi"),
    ("IBAN",          "CRITICAL", "IBAN: TR330006100519786457841326 transfer alindi"),
    ("TCKN",          "DEBUG",    "DEBUG seviyesi: 98765432101 kimlik sorgusu"),
]


def _post(logs: list[dict]) -> None:
    body = json.dumps(logs).encode()
    req = urllib.request.Request(
        f"{MIDDLEWARE_URL}/logs",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10):
        pass


def _recent_container_output(container: str, since_seconds: int = 2) -> str:
    result = subprocess.run(
        ["docker", "logs", container, f"--since={since_seconds}s"],
        capture_output=True,
        text=True,
    )
    return result.stdout + result.stderr


def _make_log(level: str, message: str) -> dict:
    return {
        "timestamp": "2026-01-01T00:00:00Z",
        "level": level,
        "sender_id": "SVC-TEST",
        "transaction_no": "TX-TEST001",
        "message": message,
    }


def run() -> None:
    try:
        urllib.request.urlopen(f"{MIDDLEWARE_URL}/health", timeout=5)
    except urllib.error.URLError:
        print("HATA: middleware erisilemedi. docker-compose up --build -d calistirin.")
        sys.exit(1)

    container = _find_container()
    passed = 0
    failed = 0

    for label, level, message in TEST_CASES:
        _post([_make_log(level, message)])
        time.sleep(0.4)
        output = _recent_container_output(container)

        pattern = SENSITIVE_PATTERNS[label]
        if pattern.search(output):
            print(f"FAIL [{label}] ham veri hala cikista: {message[:50]!r}")
            failed += 1
        else:
            print(f"PASS [{label}] maskelendi: {message[:50]!r}")
            passed += 1

    print(f"\nSonuc: {passed} PASS / {failed} FAIL")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    run()
