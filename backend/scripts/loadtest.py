"""Thread-based load test (same scenario as locustfile.py, for machines where Locust's gevent cannot load).

    python scripts/make_load_tokens.py 20
    python scripts/loadtest.py --users 30 --seconds 60

Visitors browse cached public pages on the website; learners call the API with their tokens. Prints
requests/second and latency percentiles per request type.
"""
import argparse
import json
import random
import statistics
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

LESSONS = [1, 5, 14, 20, 28, 34, 41]


def visitor_task(web):
    r = random.random()
    if r < 0.3:
        return "/[locale]", "GET", f"{web}{random.choice(['/bn', '/en', '/ar'])}", None
    if r < 0.7:
        return "/bn/lessons/[id]", "GET", f"{web}/bn/lessons/{random.choice(LESSONS)}", None
    if r < 0.9:
        return "/bn/saudi", "GET", f"{web}/bn/saudi", None
    return "/bn/courses/[slug]", "GET", f"{web}/bn/courses/madinah-companion", None


def learner_task(api):
    r = random.random()
    if r < 0.18:
        return "dashboard", "GET", f"{api}/api/v1/progress/dashboard/", None
    if r < 0.55:
        return "lesson detail", "GET", f"{api}/api/v1/lessons/{random.choice(LESSONS)}/", None
    if r < 0.82:
        return "check answer", "POST", f"{api}/api/v1/exercises/questions/260/check/", {"response_text": "كتاب"}
    if r < 0.91:
        return "revision", "GET", f"{api}/api/v1/revision/", None
    return "saudi phrases", "GET", f"{api}/api/v1/saudi/expressions/?situation=shopping", None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default="http://127.0.0.1:3100")
    ap.add_argument("--api", default="http://127.0.0.1:8100")
    ap.add_argument("--users", type=int, default=30)
    ap.add_argument("--seconds", type=int, default=60)
    args = ap.parse_args()
    tokens = json.loads((Path(__file__).parent / "load_tokens.json").read_text())
    stats = defaultdict(list)
    errors = defaultdict(int)
    lock = threading.Lock()
    stop = time.monotonic() + args.seconds

    def user(i):
        learner = i % 5 >= 3  # 60 % visitors, 40 % learners (Locust weights 3:2)
        token = tokens[i % len(tokens)]
        while time.monotonic() < stop:
            name, method, url, body = learner_task(args.api) if learner else visitor_task(args.web)
            headers = {"Authorization": f"Bearer {token}"} if learner else {}
            data = None
            if body is not None:
                data = json.dumps(body).encode()
                headers["Content-Type"] = "application/json"
            start = time.perf_counter()
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=headers),
                                            timeout=30) as resp:
                    resp.read()
                    ok = resp.status < 400
            except urllib.error.HTTPError as exc:
                ok = False
                name_err = f"{name} HTTP {exc.code}"
            except Exception as exc:  # noqa: BLE001
                ok = False
                name_err = f"{name} {type(exc).__name__}"
            elapsed = (time.perf_counter() - start) * 1000
            with lock:
                stats[name].append(elapsed)
                if not ok:
                    errors[name_err] += 1
            time.sleep(random.uniform(1, 3) if not learner else random.uniform(1, 4))

    threads = []
    for i in range(args.users):  # ramp up 5 users per second
        t = threading.Thread(target=user, args=(i,), daemon=True)
        t.start()
        threads.append(t)
        if i % 5 == 4:
            time.sleep(1)
    for t in threads:
        t.join()

    def pct(values, p):
        values = sorted(values)
        return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]

    total = sum(len(v) for v in stats.values())
    print(f"{args.users} users, {args.seconds}s: {total} requests, {total / args.seconds:.1f} req/s, "
          f"errors {sum(errors.values())}")
    print(f"{'request':22} {'count':>6} {'median':>8} {'p95':>8} {'max':>8}  (ms)")
    for name, values in sorted(stats.items()):
        print(f"{name:22} {len(values):6} {statistics.median(values):8.0f} {pct(values, 95):8.0f} {max(values):8.0f}")
    for name, n in sorted(errors.items()):
        print(f"  error: {name} x{n}")


if __name__ == "__main__":
    main()
