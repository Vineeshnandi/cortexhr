"""Load test:  python loadtest.py https://your-address 100     (set CORTEXHR_API_KEY first)"""
import os, sys, time, urllib.error, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE, N = sys.argv[1].rstrip("/"), (int(sys.argv[2]) if len(sys.argv) > 2 else 100)
KEY = os.environ.get("CORTEXHR_API_KEY", "")
body = (Path(__file__).resolve().parent / "examples" / "paybands.json").read_bytes()

def one(_):
    req = urllib.request.Request(BASE + "/v1/paybands/recommend", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "X-API-Key": KEY})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as r: code = r.status; r.read()
    except urllib.error.HTTPError as e: code = e.code
    except Exception as e: code = type(e).__name__
    return code, (time.perf_counter() - t) * 1000

t0 = time.perf_counter()
with ThreadPoolExecutor(max_workers=N) as ex: res = list(ex.map(one, range(N)))
wall = time.perf_counter() - t0
ms = sorted(m for _, m in res); pct = lambda p: ms[min(len(ms) - 1, int(p / 100 * len(ms)))]
print(f"{N} requests at once to {BASE}")
print("answers:", dict(Counter(c for c, _ in res)))
print(f"time per request: median {pct(50):.0f} ms | 95th {pct(95):.0f} ms | slowest {ms[-1]:.0f} ms | total {wall:.1f} s | {N / wall:.1f} requests per second")