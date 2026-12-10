"""
Artificial load for the Lab 13 dashboard: sends a mix of API requests for a while, so the
Grafana panels move and the LmsHighRequestRate alert fires. Standard library only.

    python monitoring/load.py                      # 90 s, 4 parallel senders, localhost:8080
    python monitoring/load.py --seconds 30 --workers 8
    python monitoring/load.py --url http://localhost:8080

The mix: health checks (200), class list without login (401), a wrong login (400/401) and a
page that does not exist (404), so the status-code and error panels show more than one line.
"""

import argparse
import json
import threading
import time
import urllib.error
import urllib.request
from collections import Counter

REQUESTS = [
    ("GET", "/api/health/", None),
    ("GET", "/api/health/", None),
    ("GET", "/api/health/", None),
    ("GET", "/api/classes/", None),
    ("POST", "/api/auth/login/", {"email": "load@example.com", "password": "wrong-password"}),
    ("GET", "/api/no-such-endpoint/", None),
]


def send(base_url, method, path, body):
    """Send one request and return its status code (0 if the server could not be reached)."""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base_url + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, TimeoutError):
        return 0


def worker(base_url, deadline, statuses, lock):
    """Send the REQUESTS mix again and again until the deadline."""
    index = 0
    while time.monotonic() < deadline:
        method, path, body = REQUESTS[index % len(REQUESTS)]
        status = send(base_url, method, path, body)
        with lock:
            statuses[status] += 1
        index += 1


def print_summary(statuses, lock, start):
    """Print how many requests were sent so far, per second, and by status code."""
    with lock:
        total = sum(statuses.values())
        summary = dict(sorted(statuses.items()))
    elapsed = time.monotonic() - start
    print(f"  {elapsed:5.0f} сек: {total} хүсэлт ({total / elapsed:.1f}/сек), статус: {summary}")


def main():
    """Parse the arguments, run the senders and print a summary every 10 seconds."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", maxsplit=1)[0])
    parser.add_argument("--url", default="http://localhost:8080", help="the site (nginx)")
    parser.add_argument("--seconds", type=int, default=90, help="how long to send requests")
    parser.add_argument("--workers", type=int, default=4, help="parallel senders")
    args = parser.parse_args()

    statuses, lock = Counter(), threading.Lock()
    deadline = time.monotonic() + args.seconds
    threads = [
        threading.Thread(target=worker, args=(args.url, deadline, statuses, lock), daemon=True)
        for _ in range(args.workers)
    ]
    print(f"{args.url} руу {args.seconds} секунд, {args.workers} зэрэг хүсэлт илгээж байна…")
    start = time.monotonic()
    for thread in threads:
        thread.start()
    while time.monotonic() + 10 < deadline:
        time.sleep(10)
        print_summary(statuses, lock, start)
    for thread in threads:
        thread.join()
    print_summary(statuses, lock, start)
    if statuses[0]:
        print("Анхаар: 0 = сервер хариу өгөөгүй. `docker compose up -d` ажиллаж байна уу?")


if __name__ == "__main__":
    main()
