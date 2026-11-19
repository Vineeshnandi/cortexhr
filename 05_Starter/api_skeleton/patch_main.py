"""Run once from api_skeleton:  python patch_main.py   (saves app/main.py.bak first)"""
from pathlib import Path

p = Path("app/main.py")
t = p.read_text(encoding="utf-8")
if "more_router" in t:
    raise SystemExit("main.py is already patched: nothing to do")
Path("app/main.py.bak").write_text(t, encoding="utf-8")


def swap(text, old, new):
    assert text.count(old) == 1, "expected exactly one copy of: " + old[:70]
    return text.replace(old, new)


t = swap(t, "from fastapi import FastAPI, HTTPException\n", '''import hmac, logging, os, time
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import APIKeyHeader

load_dotenv()  # local development only: reads a .env file if there is one
''')

t = swap(t, "from models.reasons import attendance_reason, payroll_features, payroll_reason\n",
         "from models.reasons import attendance_reason, payroll_features, payroll_reason\n"
         "from app.more_models import VERSIONS as MORE_VERSIONS, router as more_router\n")

t = swap(t, 'app = FastAPI(title="CortexHR API", version="0.2.0")\n', '''logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("cortexhr")
STARTED = time.time()
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_key(request: Request, key: str | None = Depends(api_key_header)):
    expected = os.environ.get("CORTEXHR_API_KEY")  # set on the host, never in the repository
    if expected and not request.url.path.endswith("/v1/health") and not hmac.compare_digest((key or "").encode(), expected.encode()):
        raise HTTPException(401, "Missing or wrong X-API-Key")


app = FastAPI(title="CortexHR API", version="1.0.0", dependencies=[Depends(require_key)])


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        raise
    log.info("%s %s -> %s in %.0f ms", request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
    return response
''')

t = swap(t, '@app.get("/v1/health")\ndef health(): return {"status": "ok", "service": "cortexhr"}\n', '''@app.get("/v1/health")
def health():
    return {"status": "ok", "service": "cortexhr", "api_version": app.version, "uptime_seconds": round(time.time() - STARTED),
            "models": {"anomaly-attendance": MODELS["attendance"]["version"], "anomaly-payroll": MODELS["payroll"]["version"],
                       "chat": "chat-intent-v1", **MORE_VERSIONS}}
''')

t = swap(t, '@app.get("/v1/attrition/risk/{employee_id}", response_model=RiskOut)\n'
            'def attrition(employee_id: str): raise HTTPException(501, "CX-14: load your saved model and explain the score")\n', "")

t = t.rstrip() + "\n\n\napp.include_router(more_router)\n"
p.write_text(t, encoding="utf-8")
print("patched app/main.py (backup saved as app/main.py.bak)")