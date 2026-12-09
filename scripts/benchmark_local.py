"""Bounded latency smoke on the local, disposable CI service only."""

import json
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:10000"


def request(path, body=None, cookie=None):
    headers = {"X-Harmony-Admin": "1", "Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    started = time.perf_counter()
    req = Request(
        BASE + path,
        headers=headers,
        data=json.dumps(body).encode() if body is not None else None,
    )
    with urlopen(req, timeout=15) as response:
        payload = response.read()
        return (time.perf_counter() - started) * 1000, payload, response.headers


def report(label, samples):
    values = sorted(samples)
    p95 = values[max(0, (len(values) * 95 + 99) // 100 - 1)]
    print(
        f"{label}: n={len(values)} p50={statistics.median(values):.1f}ms "
        f"p95={p95:.1f}ms max={max(values):.1f}ms"
    )


with ThreadPoolExecutor(max_workers=8) as executor:
    report("menu", list(executor.map(lambda _: request("/api/menu")[0], range(40))))
    report("health", list(executor.map(lambda _: request("/api/health")[0], range(10))))
_, _, headers = request(
    "/api/admin/login", {"password": os.environ["SMOKE_ADMIN_PASSWORD"]}
)
cookie = headers["Set-Cookie"].split(";", 1)[0]
report("admin_menu", [request("/api/admin/menu", cookie=cookie)[0] for _ in range(10)])
elapsed, payload, _ = request(
    "/api/orders/pdf", {"items": [{"product_id": 25, "variant": "Large", "quantity": 1}]}
)
report("pdf_create", [elapsed])
elapsed, payload, _ = request(json.loads(payload)["pdf_path"])
assert payload.startswith(b"%PDF")
report("pdf_download", [elapsed])
request("/api/admin/logout", {}, cookie=cookie)
