"""Smoke test:  python smoke_test.py https://your-live-address     (set CORTEXHR_API_KEY if the server has a key)"""
import json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
KEY = (os.environ.get("CORTEXHR_API_KEY") or "").strip() or None
if KEY and any(c.isspace() for c in KEY):
    sys.exit("CORTEXHR_API_KEY contains spaces or line breaks: it is not a key. Set it again.")
EX = Path(__file__).resolve().parent / "examples"
ex = lambda n: json.loads((EX / n).read_text())
results = []

def call(method, path, body=None, key=True):
    headers = {"Content-Type": "application/json"}
    if key and KEY: headers["X-API-Key"] = KEY
    req = urllib.request.Request(BASE + path, method=method, headers=headers, data=None if body is None else json.dumps(body).encode())
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=90) as r: code, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e: code, text = e.code, e.read().decode()
    try: data = json.loads(text)
    except ValueError: data = text
    return code, data, (time.perf_counter() - t) * 1000

def check(method, path, body=None, expect=200, test=lambda d: True, key=True):
    code, data, ms = call(method, path, body, key)
    try: ok = code == expect and bool(test(data))
    except Exception as e: ok, data = False, f"{data} ({type(e).__name__}: {e})"
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {method:4} {path:<34} {code}  {ms:6.0f} ms")
    if not ok: print("      ->", str(data)[:300])
    return data

print("waiting for", BASE, "(a sleeping free host can take about a minute)")
for _ in range(30):
    try:
        if call("GET", "/v1/health", key=False)[0] == 200: break
    except Exception: pass
    time.sleep(5)

h = check("GET", "/v1/health", key=False, test=lambda d: d["status"] == "ok" and len(d["models"]) >= 7)
if isinstance(h, dict): print("      models:", h.get("models"))
check("POST", "/v1/anomaly/attendance", ex("attendance_impossible.json"), test=lambda d: d["reason_code"] == "IMPOSSIBLE_HOURS")
check("POST", "/v1/anomaly/payroll", ex("payroll_negative_net.json"), test=lambda d: d["reason_code"] == "NEGATIVE_NET_PAY" and d["money_at_risk"] > 0)
check("POST", "/v1/chat", ex("chat_faq.json"), test=lambda d: d["reply"] and d["intent"])
stored = check("GET", "/v1/attrition/risk/EMP-0002", test=lambda d: d["top_reason_1"] and "human review" in d["model_note"])
live = check("POST", "/v1/attrition/score", ex("attrition_score.json"), test=lambda d: 0 <= d["risk_score_12m"] <= 1 and d["risk_band"] in ("Low", "Medium", "High"))
if isinstance(stored, dict) and isinstance(live, dict) and "risk_score_12m" in stored and "risk_score_12m" in live:
    ok = abs(stored["risk_score_12m"] - live["risk_score_12m"]) <= 0.002
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  live attrition score matches the stored report: {live['risk_score_12m']} vs {stored['risk_score_12m']}")
check("POST", "/v1/resume/rank", ex("rank.json"),
      test=lambda d: d["results"][0]["resume_id"] == "RES-0138" and abs(d["results"][0]["score"] - 0.9607) < 0.0015)
check("POST", "/v1/paybands/recommend", ex("paybands.json"), test=lambda d: 0 < d["low"] < d["mid"] < d["high"])
check("GET", "/v1/forecast/headcount?department_id=ALL&metric=headcount_end",
      test=lambda d: len(d) == 6 and all(r["lower_80"] <= r["forecast_value"] <= r["upper_80"] for r in d))
check("GET", "/v1/monitoring", test=lambda d: d["status"] in ("OK", "WATCH", "ALERT") and "drift" in d and "twin_resumes" in d)
check("POST", "/v1/anomaly/attendance", ex("attendance_bad_input.json"), expect=422)
check("GET", "/v1/attrition/risk/EMP-9999", expect=404)
if KEY: check("POST", "/v1/anomaly/attendance", ex("attendance_impossible.json"), expect=401, key=False)

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
